"""Small, dependency-free preferences and observable resource policy."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Policy:
    idle_poll: int
    active_poll: int
    autosave: int
    log_poll: int
    idle_tick: int
    motion: bool

POLICIES={
    'Econômico':Policy(500,150,120_000,5000,10_000,False),
    'Equilibrado':Policy(250,100,60_000,2500,5000,True),
    'Responsivo':Policy(100,100,30_000,2500,3000,True),
}
GAMING_POLICY=Policy(750,150,120_000,7500,15_000,False)
PALETTES={
    'Wraeclast':('#14171c','#20252d','#e6e0d6','#d7b675'),
    'Grafite':('#181b20','#252a31','#eef0f3','#9fc7e8'),
    'Alto contraste':('#0b0c0e','#17191e','#ffffff','#ffdb80'),
}
DEFAULT={'mode':'Equilibrado','palette':'Wraeclast','font':10,'pin':True,'motion':True}

def preferences(value):
    v=value if isinstance(value,dict) else {}
    return {'mode':v.get('mode') if isinstance(v.get('mode'),str) and v['mode'] in POLICIES else DEFAULT['mode'],
            'palette':v.get('palette') if isinstance(v.get('palette'),str) and v['palette'] in PALETTES else DEFAULT['palette'],
            'font':v.get('font') if type(v.get('font')) is int and 9<=v['font']<=13 else DEFAULT['font'],
            'pin':v.get('pin') if type(v.get('pin')) is bool else DEFAULT['pin'],
            'motion':v.get('motion') if type(v.get('motion')) is bool else DEFAULT['motion']}

def policy(value):return POLICIES[preferences(value)['mode']]

def animate(value):return preferences(value)['motion'] and policy(value).motion

class AdaptiveQueue:
    """Session-only bounded backoff of the existing Tk queue timer.

    A received message or busy worker resets the idle streak. Windows keeps
    a tighter bound because global hotkeys arrive through this same queue.
    No new timer, system sampling or persistence.
    """
    def __init__(self):self.reset()
    def reset(self):self.idle_cycles=0
    def observe(self, *, gaming, active, handled):
        if not gaming or active or handled:self.reset()
        else:self.idle_cycles=min(8,self.idle_cycles+1)
    def delay(self, policy, *, gaming, active, hidden, windows):
        if active:
            self.reset();return policy.active_poll
        if not gaming or self.idle_cycles<8:return policy.idle_poll
        return 2000 if hidden and not windows else 1000
