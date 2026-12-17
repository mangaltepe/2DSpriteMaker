"""Compile transitions between authored choreography endpoints."""
import numpy as np
from studio.volume.motion.plan import Choreography, Beat, Step

def compile_transition(source, target, duration=0.5, recovery_steps=False):
    a,b=Choreography.model_validate(source),Choreography.model_validate(target)
    if a.gait or b.gait:
        raise ValueError("Continuous gait phase transitions are not supported")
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
