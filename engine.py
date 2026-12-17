"""Deterministic normalized Pong court; host alone owns physics and scores."""
import math,random
class Engine:
    radius=.012
    half_paddle=.095
    def __init__(self,rng=None):
        self.windows=[0.,0.];self.cooldown=[0.,0.];self.swings=[0,0];self.hits=[0,0]
        self.rng=rng or random.Random();self.p=[.5,.5];self.score=[0,0];self.winner=None
        self.serve(1);self.countdown=3.
    def serve(self,direction):
        self.x=self.y=.5;angle=self.rng.uniform(-.45,.45)
        self.vx=direction*.43*math.cos(angle);self.vy=.43*math.sin(angle);self.countdown=1.3
    def move(self,side,y):self.p[side]=max(self.half_paddle,min(1-self.half_paddle,y))
    def swing(self,side):
        if self.cooldown[side]>0 or self.countdown>0 or self.winner is not None:return False
        self.windows[side]=.34;self.cooldown[side]=.48;self.swings[side]+=1;return True
    def step(self,dt):
        dt=max(0,min(dt,.04))
        for i in (0,1):
            self.windows[i]=max(0,self.windows[i]-dt);self.cooldown[i]=max(0,self.cooldown[i]-dt)
        if self.winner is not None:return
        if self.countdown>0:self.countdown=max(0,self.countdown-dt);return
        oldx=self.x;self.x+=self.vx*dt;self.y+=self.vy*dt
        if self.y<self.radius:self.y=2*self.radius-self.y;self.vy=abs(self.vy)
        if self.y>1-self.radius:self.y=2*(1-self.radius)-self.y;self.vy=-abs(self.vy)
        for side,plane in ((0,.045+self.radius),(1,.955-self.radius)):
            incoming=(side==0 and self.vx<0 and oldx>=plane>=self.x) or (side==1 and self.vx>0 and oldx<=plane<=self.x)
            if incoming and .025<self.windows[side]<.32 and abs(self.y-self.p[side])<=self.half_paddle+self.radius:
                self.windows[side]=0;self.hits[side]+=1
                hit=max(-1,min(1,(self.y-self.p[side])/self.half_paddle));speed=min(.88,math.hypot(self.vx,self.vy)*1.07)
                self.vx=(1 if side==0 else -1)*speed*math.cos(hit*.95);self.vy=speed*math.sin(hit*.95);self.x=plane
        scorer=1 if self.x<-.03 else 0 if self.x>1.03 else None
        if scorer is not None:
            self.score[scorer]+=1
            if self.score[scorer]>=3:self.winner=scorer
            else:self.serve(1 if scorer==0 else -1)
    def state(self):return dict(x=self.x,y=self.y,p=self.p[:],score=self.score[:],countdown=self.countdown,winner=self.winner,vx=self.vx,vy=self.vy,swings=self.swings[:],hits=self.hits[:])
