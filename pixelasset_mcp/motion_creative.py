"""Compile transitions between authored choreography endpoints."""
import numpy as np
from studio.volume.motion.plan import Choreography, Beat, Step

def compile_transition(source, target, duration=0.5, recovery_steps=False):
    a,b=Choreography.model_validate(source),Choreography.model_validate(target)
    if a.gait or b.gait or a.foot_tracks or b.foot_tracks:
        return compile_contact_transition(a,b,duration)
    if (a.steps or b.steps) and not recovery_steps:
        raise ValueError("Enable recovery_steps for authored footstep recovery")
    if any(s.start<0 for s in a.steps+b.steps):
        raise ValueError("Cannot transition from or into an in-flight boundary step")
    # Standalone recovery score starts at the neutral foot anchors. It
    # restores the source endpoint stance via explicit relative offsets.
    steps=[]
    if recovery_steps:
        for side,start,end in (("L",0.05,0.45),("R",0.55,0.95)):
            offset=tuple(-sum(s.offset[i] for s in a.steps if s.side==side) for i in range(3))
            if any(abs(v)>1e-6 for v in offset):
                steps.append(Step(side=side,start=start,end=end,offset=offset,lift=8))
    first,last=a.beats[-1],b.beats[0]
    channels=("root","torso","gaze","right","left","wrist")
    beats=[]
    for t in (0,.25,.5,.75,1):
        u=t*t*t*(10+t*(-15+6*t))
        data={"t":t,"phase":"transition","tension":1 if t in (0,1) else 0,
              "support":(1-u)*first.support+u*last.support}
        for key in channels:
            x,y=np.asarray(getattr(first,key)),np.asarray(getattr(last,key))
            delta=y-x
            if key=="wrist":
                delta=(delta+180)%360-180
            data[key]=(x+u*delta).tolist()
        beats.append(Beat.model_validate(data))
    plan=Choreography(action="Transition",duration=duration,beats=beats,controls=b.controls,limits=b.limits,steps=steps)
    return {"score":plan.model_dump(mode="json"),
            "note":"Standalone transition proposal; recovery offsets are relative to neutral anchors, not inherited world contacts. Inspect reach and contacts. No asset saved."}


def adapt_motion_score(score, momentum=0.65, adaptive_reach=1.0, balance=0.65, pole_stability=0.5):
    """Return an editable score with opt-in motion response controls."""
    plan=Choreography.model_validate(score)
    data=plan.model_dump(mode="json")
    data["controls"].update(momentum=momentum,adaptive_reach=adaptive_reach,balance=balance,pole_stability=pole_stability)
    result=Choreography.model_validate(data)
    return {"score":result.model_dump(mode="json"),
            "note":"Reach limiting uses actual arm lengths at playback; momentum is a bounded procedural response, not rigid-body simulation."}


def compile_contact_transition(a,b,duration):
    """Blend task-space endpoints and explicit foot trajectories at selected clip boundaries."""
    from studio.volume.motion.constraints import feet
    from studio.volume.motion.plan import FootTrack, FootKey
    from studio.volume.motion.curves import Curve
    channels=("root","torso","gaze","right","left")
    def endpoint(plan,t):
        curve=Curve([k.t for k in plan.beats],
                    [sum((list(getattr(k,c)) for c in channels),[]) for k in plan.beats],
                    [k.tension for k in plan.beats],plan.periodic)
        return np.asarray(curve(t)),np.asarray(curve.dv[-1 if t==1 else 0])/plan.duration
    x,v=endpoint(a,1)
    y,w=endpoint(b,0)
    beats=[]
    for t in (0,.25,.5,.75,1):
        p=(2*t**3-3*t*t+1)*x+(t**3-2*t*t+t)*duration*v+(-2*t**3+3*t*t)*y+(t**3-t*t)*duration*w
        data={c:np.clip(p[i*3:i*3+3],-150,150).tolist() for i,c in enumerate(channels)}
        data.update(t=t,phase="contact transition",support=(1-t)*a.beats[-1].support+t*b.beats[0].support,
                    wrist=((1-t)*np.asarray(a.beats[-1].wrist)+t*np.asarray(b.beats[0].wrist)).tolist())
        if t in (0,1):
            derivative=v if t==0 else w
            data["tangents"]={c:np.clip(derivative[i*3:i*3+3]*duration,-800,800).tolist() for i,c in enumerate(channels)}
        beats.append(Beat.model_validate(data))
    tracks=[]
    for side,sign in (("L",-1),("R",1)):
        def contact(plan,t):
            ankle,rot,stance,pivot=feet(plan,t,1,1,1)[side]
            base=ankle+rot@pivot-np.array([0,0,pivot[2]])
            offset=base-np.array([sign*14,0,sign*3])
            pitch=float(np.degrees(np.arctan2(rot[2,1],rot[1,1])))
            return offset,pitch,stance
        p,pa,ca=contact(a,1)
        q,pb,cb=contact(b,0)
        start,end=(.05,.45) if side=="L" else (.55,.95)
        keys=[FootKey(t=0,offset=p.tolist(),pitch=pa,contact=ca),
              FootKey(t=start,offset=p.tolist(),pitch=pa,contact=ca),
              FootKey(t=(start+end)/2,offset=((p+q)/2+np.array([0,8,0])).tolist(),pitch=(pa+pb)/2,contact=False),
              FootKey(t=end,offset=q.tolist(),pitch=pb,contact=cb),
              FootKey(t=1,offset=q.tolist(),pitch=pb,contact=cb)]
        tracks.append(FootTrack(side=side,keys=keys))
    plan=Choreography(action="Contact transition",duration=duration,beats=beats,foot_tracks=tracks,controls=b.controls,limits=b.limits)
    return {"score":plan.model_dump(mode="json"),"note":"Task-space boundary velocity and nominal foot contact transition; actual rig, gait arm swing, world travel and spring continuity require playback verification."}
