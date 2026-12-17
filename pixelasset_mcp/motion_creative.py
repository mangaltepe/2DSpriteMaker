"""Compile transitions between authored choreography endpoints."""
import numpy as np
from studio.volume.motion.plan import Choreography, Beat

def compile_transition(source, target, duration=0.5):
    a,b=Choreography.model_validate(source),Choreography.model_validate(target)
    if a.gait or b.gait or a.steps or b.steps:
        raise ValueError("Grounded transition currently requires stationary-foot scores")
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
    plan=Choreography(action="Transition",duration=duration,beats=beats,controls=b.controls,limits=b.limits)
    return {"score":plan.model_dump(mode="json"),
            "note":"Stationary-foot transition proposal; inspect reach and contacts before rendering. No asset saved."}


def adapt_motion_score(score, momentum=0.65, adaptive_reach=1.0, balance=0.65, pole_stability=0.5):
    """Return an editable score with opt-in motion response controls."""
    plan=Choreography.model_validate(score)
    data=plan.model_dump(mode="json")
    data["controls"].update(momentum=momentum,adaptive_reach=adaptive_reach,balance=balance,pole_stability=pole_stability)
    result=Choreography.model_validate(data)
    return {"score":result.model_dump(mode="json"),
            "note":"Reach limiting uses actual arm lengths at playback; momentum is a bounded procedural response, not rigid-body simulation."}
