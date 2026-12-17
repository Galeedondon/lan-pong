#!/usr/bin/env python3
import os
os.environ.setdefault('GDK_BACKEND','x11')
import base64,concurrent.futures,collections,html,json,math,secrets,signal,socket,threading,time
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import urllib.request,urllib.error
import gi
gi.require_version('Gtk','3.0')
from gi.repository import Gtk,Gdk,GLib
import cairo
from engine import Engine
from protocol import pack,unpack,address
from view import render,layout
BASE=Path(__file__).resolve().parent
CONFIG=json.loads((Path.home()/'.config/lan-pong/config.json').read_text())
TOKEN=secrets.token_hex(32)
POOL=concurrent.futures.ThreadPoolExecutor(max_workers=4)

def ui(fn):
    result=concurrent.futures.Future()
    def invoke():
        try:result.set_result(fn())
        except Exception as exc:result.set_exception(exc)
        return False
    GLib.idle_add(invoke)
    return result.result(timeout=4)

def request(peer,path,body):
    req=urllib.request.Request('http://'+peer+':8771'+path,data=pack(body,CONFIG['key']),headers={'Content-Type':'application/json'},method='POST')
    # Explicit no-proxy opener: LAN addresses must never reach an external proxy.
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req,timeout=3) as r:return json.load(r)

class Overlay(Gtk.Window):
    def __init__(self,app):
        super().__init__(title='LAN Pong · 桌面對決');self.app=app
        self.set_decorated(False);self.set_keep_above(True);self.set_skip_taskbar_hint(True);self.set_skip_pager_hint(True)
        self.set_app_paintable(True);visual=self.get_screen().get_rgba_visual()
        if visual:self.set_visual(visual)
        monitor=Gdk.Display.get_default().get_primary_monitor() or Gdk.Display.get_default().get_monitor(0)
        area=monitor.get_geometry();self.move(area.x,area.y);self.set_default_size(area.width,area.height)
        self.button_down=False;self.canvas=Gtk.DrawingArea();self.canvas.set_can_focus(True)
        self.canvas.add_events(Gdk.EventMask.POINTER_MOTION_MASK|Gdk.EventMask.BUTTON_PRESS_MASK|Gdk.EventMask.KEY_PRESS_MASK)
        self.canvas.connect('draw',self.draw);self.canvas.connect('motion-notify-event',self.motion)
        self.canvas.connect('button-press-event',self.click);self.connect('key-press-event',self.key)
        self.connect('delete-event',lambda *a:(app.end('你已離開遊戲',notify=True),True)[1]);self.add(self.canvas)
        self.show_all();self.present();self.canvas.grab_focus();self.canvas.get_window().set_cursor(Gdk.Cursor.new_for_display(self.get_display(),Gdk.CursorType.CROSSHAIR))
    def position(self,px):
        w=self.canvas.get_allocated_width();h=self.canvas.get_allocated_height();cx,far,near,span=layout(w,h)
        value=max(.095,min(.905,(px-cx)/max(1,span)+.5))
        previous=self.app.mouse;self.app.mouse=value if self.app.side==0 else 1-value
        self.app.lean=max(-1,min(1,(self.app.mouse-previous)*40))
    def sample_mouse(self):
        pointer=self.get_display().get_default_seat().get_pointer()
        if pointer is None:return
        screen,px,py=pointer.get_position();wx,wy=self.get_position();self.position(px-wx)
        under,dx,dy,mask=self.get_window().get_device_position(pointer);down=bool(mask&Gdk.ModifierType.BUTTON1_MASK)
        if down and not self.button_down:self.app.swing()
        self.button_down=down
    def motion(self,widget,event):
        self.position(event.x);return True
    def click(self,widget,event):
        if event.x>self.canvas.get_allocated_width()-160 and event.y<70:self.app.end('你已離開遊戲',notify=True)
        elif event.button==1:self.app.swing()
        return True
    def key(self,widget,event):
        if event.keyval==Gdk.KEY_Escape:self.app.end('你已離開遊戲',notify=True);return True
        return False
    def draw(self,widget,c):
        now=time.monotonic();age=now-self.app.swing_at
        progress=age/.42 if 0<=age<.42 else 0
        other_age=now-self.app.other_swing_at;other=math.sin(math.pi*other_age/.42) if 0<=other_age<.42 else 0
        render(c,widget.get_allocated_width(),widget.get_allocated_height(),self.app.state,self.app.side,self.app.mouse,self.app.phase,self.app.result_text,self.app.bot,progress,other,self.app.lean,now)
        return False

class App:
    def __init__(self):
        self.phase='idle';self.detail='準備好了，邀請朋友來一局。';self.peer='';self.gid='';self.side=0
        self.swing_at=-100.;self.other_swing_at=-100.;self.swing_seq=0;self.remote_swing_seq=0;self.seen_swings=0;self.lean=0
        self.bot=False;self.engine=None;self.window=None;self.dialog=None;self.mouse=.5;self.state=Engine().state();self.seq=0;self.last_seq=-1
        self.last_seen=0;self.deadline=0;self.result_text='';self.last_tick=time.monotonic();self.last_send=0
        self.udp=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);self.udp.bind((CONFIG['local_ip'],8772));self.udp.settimeout(1)
        threading.Thread(target=self.receive,daemon=True).start();GLib.timeout_add(16,self.tick)
    def status(self):return dict(phase=self.phase,detail=self.detail,peer=self.peer,score=self.state['score'],paddles=self.state['p'],ball=[self.state['x'],self.state['y']],token=TOKEN,default_peer=CONFIG['peer_ip'])
    def swing(self):
        now=time.monotonic()
        if self.phase!='playing' or self.state.get('countdown',0)>0 or now-self.swing_at<.48:return
        self.swing_at=now;self.swing_seq+=1
        if self.side==0:self.engine.swing(0)
    def practice(self):
        if self.phase!='idle':raise ValueError('已有邀請或遊戲，請先取消。')
        self.peer='';self.gid=secrets.token_hex(16);self.start(0,bot=True)
        self.detail='第一人稱陪練：滑鼠左右移動，球到面前按左鍵揮拍。先得 3 分！'
        return {'ok':True}
    def challenge(self,peer):
        if self.phase!='idle':raise ValueError('已有邀請或遊戲，請先取消。')
        peer=address(peer,CONFIG['local_ip'])
        if peer!=CONFIG['peer_ip']:raise ValueError('這個 IP 尚未與本工具配對。')
        self.peer=peer;self.gid=secrets.token_hex(16);self.phase='outgoing';self.side=0;self.deadline=time.monotonic()+30
        self.detail='已發出挑戰，等待對方接受（30 秒）…';gid=self.gid
        def send():
            try:
                version=request(peer,'/capabilities',{})
                if version.get('rules')!='first-person-swing-v2':raise ValueError('version')
                request(peer,'/invite',dict(gid=gid,name=CONFIG.get('name','朋友'),rules='first-person-swing-v2'))
            except Exception:GLib.idle_add(lambda:self.fail_if(gid,'對方尚未更新第一人稱揮拍版，或背景程式無法連線。'))
        POOL.submit(send)
        return {'ok':True}
    def fail_if(self,gid,text):
        if self.gid==gid:self.end(text)
        return False
    def incoming(self,peer,body):
        action=body['action'];gid=body['gid']
        if action=='invite':
            if body.get('rules')!='first-person-swing-v2':raise ValueError('請更新對方的第一人稱揮拍版本。')
            if self.phase!='idle':raise ValueError('對方正在遊戲或等待邀請。')
            if not isinstance(gid,str) or len(gid)!=32 or any(c not in '0123456789abcdef' for c in gid):raise ValueError('無效的邀請')
            self.peer=peer;self.gid=gid;self.side=1;self.phase='incoming';self.deadline=time.monotonic()+30;self.detail='收到挑戰，請在桌面選擇接受或拒絕。'
            self.dialog=Gtk.Dialog(title='LAN Pong · 挑戰邀請');self.dialog.set_keep_above(True);self.dialog.set_default_size(410,200)
            self.dialog.add_button('拒絕',Gtk.ResponseType.REJECT);self.dialog.add_button('接受挑戰',Gtk.ResponseType.ACCEPT)
            label=Gtk.Label(label=str(body.get('name','朋友'))[:24]+'（'+peer+'）\n邀請你打一場桌球！\n滑鼠左右移動 · 左鍵揮拍 · 先得 3 分 · Esc 離開')
            label.set_margin_top(25);label.set_margin_bottom(25);label.set_margin_start(25);label.set_margin_end(25);self.dialog.get_content_area().add(label)
            self.dialog.connect('response',self.answer);self.dialog.show_all();self.dialog.present()
        else:
            if gid!=self.gid or peer!=self.peer:raise ValueError('邀請已過期')
            if action=='accept':
                if self.phase!='outgoing':raise ValueError('邀請已過期')
                self.start(0)
            elif action in ('decline','end'):self.end('對方拒絕了挑戰。' if action=='decline' else '對方已離開。')
            else:raise ValueError('無效的動作')
        return {'ok':True}
    def answer(self,dialog,response):
        if self.phase!='incoming':dialog.destroy();return
        dialog.destroy();self.dialog=None;peer=self.peer;gid=self.gid
        if response!=Gtk.ResponseType.ACCEPT:
            POOL.submit(self.quiet_request,peer,'/decline',gid);self.end('你已拒絕挑戰。');return
        self.phase='connecting';self.detail='正在連線…';self.deadline=time.monotonic()+6
        def accepted():
            try:
                request(peer,'/accept',{'gid':gid})
                GLib.idle_add(lambda:self.start_if(gid))
            except Exception:GLib.idle_add(lambda:self.fail_if(gid,'挑戰已過期或連線失敗。'))
        POOL.submit(accepted)
    def start_if(self,gid):
        if self.gid==gid and self.phase=='connecting':self.start(1)
        return False
    def start(self,side,bot=False):
        self.swing_at=-100.;self.other_swing_at=-100.;self.swing_seq=0;self.remote_swing_seq=0;self.seen_swings=0
        self.bot=bot;self.side=side;self.phase='playing';self.mouse=.5;self.engine=Engine() if side==0 else None;self.state=Engine().state()
        self.seq=0;self.last_seq=-1;self.last_seen=time.monotonic();self.last_tick=self.last_seen;self.detail='對局中：先得 3 分獲勝。'
        self.window=Overlay(self);print('Pong game started',flush=True)
    @staticmethod
    def quiet_request(peer,path,gid):
        try:request(peer,path,{'gid':gid})
        except Exception:pass
    def end(self,text='已取消。',notify=False):
        peer=self.peer;gid=self.gid
        if self.dialog:self.dialog.destroy();self.dialog=None
        if self.window:self.window.destroy();self.window=None
        self.phase='idle';self.detail=text;self.gid='';self.engine=None
        if notify and peer and gid:POOL.submit(self.quiet_request,peer,'/end',gid)
        return {'ok':True}
    def send(self,body):
        if self.bot:return
        self.seq+=1;body.update(gid=self.gid,seq=self.seq)
        try:self.udp.sendto(pack(body,CONFIG['key']),(self.peer,8772))
        except OSError:pass
    def receive(self):
        while True:
            try:
                raw,source=self.udp.recvfrom(4097)
                if source[0]!=CONFIG['peer_ip']:continue
                obj=unpack(raw,CONFIG['key']);body=obj['body']
                if not isinstance(body.get('seq'),int):continue
                GLib.idle_add(self.packet,source[0],body)
            except socket.timeout:continue
            except (OSError,ValueError,KeyError,TypeError):continue
    def packet(self,peer,b):
        if self.phase not in ('playing','result') or peer!=self.peer or b.get('gid')!=self.gid or b['seq']<=self.last_seq:return False
        if self.side==0 and b.get('kind')=='input':
            y=b.get('y')
            if not isinstance(y,(int,float)) or not math.isfinite(y):return False
            self.engine.move(1,y)
            swing=b.get('swing',0)
            if isinstance(swing,int) and self.remote_swing_seq<swing<=self.remote_swing_seq+1000:
                self.remote_swing_seq=swing;self.engine.swing(1)
        elif self.side==1 and b.get('kind')=='state':
            state=b.get('state',{})
            try:
                values=[state['x'],state['y'],*state['p'],*state['score'],state['countdown']]
                if len(state['p'])!=2 or len(state['score'])!=2 or not all(isinstance(v,(int,float)) and math.isfinite(v) for v in values):return False
                if state['winner'] not in (None,0,1):return False
            except (KeyError,TypeError):return False
            self.state=state
            if state['winner'] is not None and self.phase=='playing':self.finish(state['winner'])
        else:return False
        self.last_seq=b['seq'];self.last_seen=time.monotonic();return False
    def finish(self,winner):
        self.phase='result';self.result_text='YOU WIN!' if winner==self.side else ('COMPUTER WINS!' if self.bot else 'FRIEND WINS!');self.detail='你贏了！' if winner==self.side else ('電腦獲勝，再來一局吧！' if self.bot else '朋友獲勝，下次再挑戰！');self.deadline=time.monotonic()+5
    def tick(self):
        now=time.monotonic();dt=now-self.last_tick;self.last_tick=now
        if self.phase in ('outgoing','incoming','connecting') and now>self.deadline:self.end('邀請逾時，請重新挑戰。',notify=True)
        if self.phase in ('playing','result'):
            if self.window and self.phase=='playing':self.window.sample_mouse()
            if self.phase=='result' and now>self.deadline:self.end(self.detail);return True
            if not self.bot and now-self.last_seen>5:self.end('連線中斷，遊戲已結束。',notify=True);return True
            if self.side==0:
                self.engine.move(0,self.mouse)
                if self.bot and self.phase=='playing':
                    target=self.engine.y+.045*math.sin(now*2.1) if self.engine.vx>0 else .5
                    delta=max(-.46*dt,min(.46*dt,target-self.engine.p[1]))
                    self.engine.move(1,self.engine.p[1]+delta)
                    if self.engine.vx>0 and .84<self.engine.x<.94:self.engine.swing(1)
                if self.phase=='playing':
                    self.engine.step(dt);self.state=self.engine.state()
                    if self.engine.winner is not None:self.finish(self.engine.winner)
            if now-self.last_send>=1/30:
                self.last_send=now
                self.send({'kind':'state','state':self.state} if self.side==0 else {'kind':'input','y':self.mouse,'swing':self.swing_seq})
            opponent=self.state.get('swings',[0,0])[1-self.side]
            if opponent!=self.seen_swings:self.seen_swings=opponent;self.other_swing_at=now
            if self.window:self.window.canvas.queue_draw()
        return True

class Server(ThreadingHTTPServer):
    daemon_threads=True
    def get_request(self):
        sock,addr=super().get_request();sock.settimeout(4);return sock,addr
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*a):pass
    def reply(self,code,obj,kind='application/json'):
        raw=obj.encode() if isinstance(obj,str) else json.dumps(obj,ensure_ascii=False).encode()
        self.send_response(code)
        headers={'Content-Type':kind+'; charset=utf-8','Content-Length':str(len(raw)),'Cache-Control':'no-store','Connection':'close','X-Content-Type-Options':'nosniff','Content-Security-Policy':"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; form-action 'self'"}
        for k,v in headers.items():self.send_header(k,v)
        self.end_headers();self.wfile.write(raw)
    def local(self):return self.server.local and self.headers.get('Host') in ('localhost:8770','127.0.0.1:8770')
    def do_GET(self):
        if not self.local():return self.reply(403,{'error':'禁止存取'})
        if self.path=='/':return self.reply(200,(BASE/'index.html').read_text(),'text/html')
        if self.path=='/status':return self.reply(200,ui(APP.status))
        self.reply(404,{'error':'不存在'})
    def do_POST(self):
        try:
            size=int(self.headers.get('Content-Length',0))
            if not 0<size<=4096 or self.headers.get('Content-Type','').split(';')[0]!='application/json':raise ValueError('無效的資料')
            if self.server.local:
                if not self.local() or self.headers.get('X-Pong-Token')!=TOKEN or self.headers.get('Origin') not in (None,'http://'+self.headers.get('Host','')) or self.headers.get('Sec-Fetch-Site')=='cross-site':return self.reply(403,{'error':'請重新整理本機網頁'})
                data=json.loads(self.rfile.read(size))
                if self.path=='/challenge':result=ui(lambda:APP.challenge(data['ip']))
                elif self.path=='/practice':result=ui(APP.practice)
                elif self.path=='/cancel':result=ui(lambda:APP.end(notify=True))
                elif self.path=='/answer':
                    def answer():
                        if APP.phase!='incoming' or APP.dialog is None:raise ValueError('沒有等待中的挑戰')
                        APP.dialog.response(Gtk.ResponseType.ACCEPT if data.get('accept') is True else Gtk.ResponseType.REJECT)
                        return {'ok':True}
                    result=ui(answer)
                else:return self.reply(404,{'error':'不存在'})
            else:
                if self.client_address[0]!=CONFIG['peer_ip']:return self.reply(403,{'error':'未配對'})
                if self.path not in ('/invite','/accept','/decline','/end','/capabilities'):return self.reply(404,{'error':'不存在'})
                try:obj=unpack(self.rfile.read(size),CONFIG['key'])
                except (ValueError,KeyError,TypeError):return self.reply(403,{'error':'簽章或時間無效'})
                with self.server.nonce_lock:
                    if obj['nonce'] in self.server.nonces:return self.reply(403,{'error':'重複的請求'})
                    self.server.nonces.append(obj['nonce'])
                if self.path=='/capabilities':return self.reply(200,{'rules':'first-person-swing-v2'})
                body=obj['body'];body['action']=self.path[1:]
                result=ui(lambda:APP.incoming(self.client_address[0],body))
            return self.reply(200,result)
        except (ValueError,KeyError,TypeError) as e:
            message=str(e) if isinstance(e,ValueError) else '無效的資料'
            code=409 if message.startswith(('已有','對方正在','邀請已過期','沒有等待')) else 400
            return self.reply(code,{'error':message})
        except Exception as e:
            print('Pong request failed:',type(e).__name__,flush=True);return self.reply(503,{'error':'背景程式忙碌，請稍後重試'})

if __name__=='__main__':
    APP=App();servers=[]
    for host,port,local in [('127.0.0.1',8770,True),(CONFIG['local_ip'],8771,False)]:
        server=Server((host,port),Handler);server.local=local;server.nonces=collections.deque(maxlen=2048);server.nonce_lock=threading.Lock();servers.append(server)
        threading.Thread(target=server.serve_forever,daemon=True).start()
    def stop(*a):GLib.idle_add(lambda:(APP.end(),Gtk.main_quit(),False)[-1])
    signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop)
    print('LAN Pong ready · localhost:8770',flush=True);Gtk.main()
    for server in servers:server.shutdown();server.server_close()
    POOL.shutdown(wait=False,cancel_futures=True)
