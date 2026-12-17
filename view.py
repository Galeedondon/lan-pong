"""First-person table projection and articulated racket/arm, drawn natively with Cairo."""
import math,cairo
from pathlib import Path
HAND=cairo.ImageSurface.create_from_png(str(Path(__file__).parent/'assets/hand-racket-sprites.png'))
BALL=cairo.ImageSurface.create_from_png(str(Path(__file__).parent/'assets/ball.png'))
CYAN=(.15,.96,.93);PINK=(1,.22,.43)
def layout(w,h):return w*.5,h*.22,h*.84,min(w*.84,h*1.36)
def project(w,h,depth,lateral):
    cx,far,near,span=layout(w,h);scale=1/(1+1.75*depth)
    return cx+(lateral-.5)*span*scale,far+(near-far)*(1-depth)*scale,scale

def path(c,points):
    c.move_to(*points[0])
    for p in points[1:]:c.line_to(*p)
    c.close_path()
def label(c,text,x,y,size,color=(1,1,1)):
    c.select_font_face('Sans',cairo.FONT_SLANT_NORMAL,cairo.FONT_WEIGHT_BOLD);c.set_font_size(size);c.set_source_rgb(*color)
    e=c.text_extents(text);c.move_to(x-e.width/2-e.x_bearing,y);c.show_text(text)
def ellipse(c,x,y,rx,ry,color):
    c.save();c.translate(x,y);c.scale(rx,ry);c.arc(0,0,1,0,math.tau);c.set_source_rgba(*color);c.fill();c.restore()

def racket(c,x,y,size,angle,swing=0,hand=False):
    """The forearm, wrist and paddle rotate around a grip rather than a bitmap."""
    c.save();c.translate(x,y);c.rotate(angle)
    if hand:
        # Forearm follows the wrist, extending from outside the lower-right view.
        skin=cairo.LinearGradient(size*.05,size*.55,size*1.9,size*1.9)
        skin.add_color_stop_rgb(0,.96,.73,.53);skin.add_color_stop_rgb(.5,.76,.46,.29);skin.add_color_stop_rgb(1,.46,.25,.17)
        c.set_source(skin);c.set_line_cap(cairo.LINE_CAP_ROUND);c.set_line_width(size*.53)
        c.move_to(size*.22,size*.72);c.curve_to(size*.7,size*1.12,size*1.4,size*1.55,size*2.05,size*2.8);c.stroke()
    # Wooden handle and layered rubber edge.
    c.set_line_cap(cairo.LINE_CAP_ROUND);c.set_line_width(size*.22);c.set_source_rgb(.37,.22,.12);c.move_to(0,size*.2);c.line_to(0,size*.95);c.stroke()
    c.set_line_width(size*.14);c.set_source_rgb(.76,.5,.27);c.move_to(-size*.025,size*.3);c.line_to(-size*.025,size*.91);c.stroke()
    face_rx=size*.59*(1-.55*swing)
    ellipse(c,0,0,face_rx+size*.04,size*.72,(.8,.65,.43,1))
    ellipse(c,0,-size*.035,face_rx,size*.69,(.12,.13,.16,1))
    c.save();c.scale(face_rx,size*.69);c.arc(0,-.045,1,0,math.tau)
    rubber=cairo.LinearGradient(-1,-1,1,1);rubber.add_color_stop_rgb(0,.96,.16,.24);rubber.add_color_stop_rgb(.5,.64,.025,.1);rubber.add_color_stop_rgb(1,.27,.015,.055)
    c.set_source(rubber);c.fill();c.restore()
    c.set_source_rgba(1,.6,.6,.25);c.set_line_width(size*.025);c.move_to(-face_rx*.65,-size*.42);c.curve_to(-face_rx*.2,-size*.61,face_rx*.25,-size*.61,face_rx*.58,-size*.43);c.stroke()
    if hand:
        # Palm and curled fingers wrap around the handle; thumb rests across it.
        ellipse(c,size*.08,size*.67,size*.28,size*.34,(.86,.59,.4,1))
        for i in range(3):
            c.set_source_rgb(.91-i*.035,.65-i*.04,.45-i*.035);c.set_line_width(size*.105)
            yy=size*(.49+i*.135);c.move_to(-size*.12,yy);c.curve_to(size*.03,yy-size*.08,size*.2,yy-size*.04,size*.24,yy+size*.045);c.stroke()
        c.set_source_rgb(.98,.73,.52);c.set_line_width(size*.13);c.move_to(size*.26,size*.79);c.curve_to(size*.3,size*.56,size*.18,size*.42,-size*.025,size*.4);c.stroke()
    c.restore()

def first_person_hand(c,x,y,size,progress,motion):
    # Distinct photographed-style wrist/grip poses, aligned by racket-head anchors.
    phases=[(0.,0),(.20,1),(.49,2),(.76,3),(1.,0)]
    progress=max(0,min(1,progress));left,right=phases[0],phases[1]
    for a,b in zip(phases,phases[1:]):
        if a[0]<=progress<=b[0]:left,right=a,b;break
    blend=(progress-left[0])/max(.001,right[0]-left[0])
    # Hold each pose; crossfade only briefly around the transition.
    blend=max(0,min(1,(blend-.37)/.26))
    anchors=[(.29,.41),(.30,.29),(.25,.29),(.31,.36)]
    cell=HAND.get_width()/2
    c.save();c.translate(x,y);c.rotate(motion*.06+math.sin(progress*math.pi)*.08)
    for frame,weight in ((left[1],1-blend),(right[1],blend)):
        if weight<=0:continue
        ax,ay=anchors[frame];c.save();c.scale(size/cell,size/cell)
        c.rectangle(-ax*cell,-ay*cell,cell,cell);c.clip()
        c.set_source_surface(HAND,-(frame%2+ax)*cell,-(frame//2+ay)*cell);c.paint_with_alpha(weight);c.restore()
    c.restore()

def render(c,w,h,state,side,mouse,phase,result,bot,swing,opponent_swing=0,motion=0,clock=0):
    c.set_operator(cairo.OPERATOR_SOURCE);c.set_source_rgba(.025,.04,.065,.20);c.paint();c.set_operator(cairo.OPERATOR_OVER)
    cx,far,near,span=layout(w,h)
    # Table top in perspective, with a thick front rail and three white markings.
    points=[project(w,h,d,l)[:2] for d,l in [(0,0),(0,1),(1,1),(1,0)]]
    path(c,[(points[0][0],near),(points[1][0],near),(points[1][0],near+12),(points[0][0],near+12)])
    c.set_source_rgb(.12,.17,.23);c.fill()
    path(c,points);g=cairo.LinearGradient(0,far,0,near);g.add_color_stop_rgba(0,.11,.23,.27,.88);g.add_color_stop_rgba(.55,.065,.17,.21,.92);g.add_color_stop_rgba(1,.045,.11,.15,.96);c.set_source(g);c.fill_preserve()
    c.set_source_rgba(.82,.95,.94,.8);c.set_line_width(2);c.stroke()
    a=project(w,h,0,.5);b=project(w,h,1,.5);c.move_to(*a[:2]);c.line_to(*b[:2]);c.set_source_rgba(.87,.97,.97,.42);c.set_line_width(1.5);c.stroke()
    # Net and posts sit above the middle of the table.
    nl=project(w,h,.5,-.015);nr=project(w,h,.5,1.015);nh=h*.068
    path(c,[(nl[0],nl[1]),(nr[0],nr[1]),(nr[0],nr[1]-nh),(nl[0],nl[1]-nh)]);c.set_source_rgba(.035,.065,.085,.56);c.fill()
    for i in range(28):
        xx=nl[0]+(nr[0]-nl[0])*i/27;c.move_to(xx,nl[1]);c.line_to(xx,nl[1]-nh)
    for i in range(5):
        yy=nl[1]-nh*i/4;c.move_to(nl[0],yy);c.line_to(nr[0],yy)
    c.set_source_rgba(.7,.85,.88,.35);c.set_line_width(.7);c.stroke()
    c.set_source_rgba(.93,1,1,.9);c.set_line_width(3);c.move_to(nl[0],nl[1]-nh);c.line_to(nr[0],nr[1]-nh);c.stroke()
    for p in (nl,nr):c.move_to(p[0],p[1]+5);c.line_to(p[0],p[1]-nh-4)
    c.set_source_rgb(.65,.75,.8);c.set_line_width(4);c.stroke()
    # Each endpoint sees itself at the near edge, including correct lateral reversal.
    own=mouse if phase=='playing' else state['p'][side]
    own_screen=own if side==0 else 1-own
    other=state['p'][1-side];other_screen=other if side==0 else 1-other
    ox,oy,os=project(w,h,1,other_screen)
    racket(c,ox,oy-h*.055-opponent_swing*h*.018,h*.056,.22-opponent_swing*.8,opponent_swing)
    depth=state['x'] if side==0 else 1-state['x'];lateral=state['y'] if side==0 else 1-state['y']
    bx,by,scale=project(w,h,depth,lateral)
    lift=(.035+.12*math.sin(math.pi*max(0,min(1,depth))))*h*scale
    ellipse(c,bx,by,13*scale,4*scale,(0,0,0,.3))
    radius=max(4,h*.019*scale)
    if swing>.3:
        c.set_source_rgba(1,.86,.6,.28*swing);c.set_line_width(radius*.9);c.move_to(bx,by-lift);c.line_to(bx+h*.035*motion,by-lift+h*.04);c.stroke()
    c.save();c.translate(bx-radius,by-lift-radius);c.scale(radius*2/BALL.get_width(),radius*2/BALL.get_height());c.set_source_surface(BALL,0,0);c.paint();c.restore()
    incoming=(state.get('vx',0)<0) if side==0 else (state.get('vx',0)>0)
    if phase=='playing' and state.get('countdown',0)<=0 and incoming and 0<depth<.20:
        label(c,'CLICK!',bx,by-lift-h*.045,15,(1,.82,.43))
    # Forehand: racket goes up and across; wrist turns, then returns to ready pose.
    rx,ry,_=project(w,h,0,own_screen);amount=math.sin(math.pi*max(0,min(1,swing)))
    rx+=amount*h*.085;ry-=h*(.015+amount*.14)
    first_person_hand(c,rx,ry,h*.48*(1+amount*.06),swing,motion)
    # Compact score above the opponent, leaving the desktop visible around the table.
    label(c,'FIRST PERSON  /  LAN TABLE TENNIS',cx,h*.067,13,(.72,.85,.88))
    label(c,str(state['score'][side])+' : '+str(state['score'][1-side]),cx,h*.126,42)
    label(c,'YOU',cx-90,h*.118,12,CYAN);label(c,'COMPUTER' if bot else 'FRIEND',cx+110,h*.118,12,PINK)
    label(c,'MOUSE LEFT / RIGHT   ·   LEFT CLICK TO SWING',w*.22,h*.055,11,(.8,.9,.92))
    label(c,'ESC / EXIT ×',w-94,43,15)
    if phase=='result':label(c,result,cx,h*.43,46,CYAN)
    elif state.get('countdown',0)>0:label(c,str(max(1,math.ceil(state['countdown']))),cx,h*.43,64)
