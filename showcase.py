#!/usr/bin/python3
"""Fullscreen, single-instance GTK4 demo. Hardware is used only while focused."""
import argparse
import logging
import signal
import sys
import time

import gi
gi.require_version('Gtk','4.0')
gi.require_version('Gdk','4.0')
from gi.repository import Gdk, GLib, GLibUnix, Gtk
import moderngl

from controller import scan
from demo import Demo
from effects import Effects
from sense import Link, Motion, Sample
from render import Scene, framing, hit_pad
from ui import draw, button_at

ID = 'local.dualsense.Showcase'
PULL_KEYS = {Gdk.KEY_q: 0, Gdk.KEY_Cyrillic_shorti: 0, Gdk.KEY_e: 1, Gdk.KEY_Cyrillic_u: 1}


class Window(Gtk.ApplicationWindow):
    def __init__(self,app,stage,windowed):
        super().__init__(application=app,title='DualSense · Демонстрация')
        self.set_default_size(1104,621)
        self.set_size_request(640,360)
        self.demo=Demo(stage)
        self.link=self.effects=self.scene=None
        self.last=self.due=self.received=0.
        self.area=Gtk.GLArea()
        self.area.set_required_version(3,3)
        self.area.set_allowed_apis(Gdk.GLAPI.GL)
        self.area.set_auto_render(False)
        self.area.connect('render',self.render)
        self.set_child(self.area)
        self.area.add_tick_callback(self.frame)
        self.connect('notify::is-active',self.focus)
        self.connect('close-request',self.close_demo)
        keys=Gtk.EventControllerKey()
        keys.connect('key-pressed',self.key)
        keys.connect('key-released',self.release_key)
        self.keys=set()
        self.add_controller(keys)
        motion=Gtk.EventControllerMotion()
        motion.connect('motion',self.motion)
        motion.connect('leave',self.leave)
        self.add_controller(motion)
        self.drawing=False
        self.cursor=None
        self.device=None
        drag=Gtk.GestureDrag()
        drag.connect('drag-begin',self.begin_drag)
        drag.connect('drag-update',self.drag)
        drag.connect('drag-end',self.end_drag)
        drag.connect('cancel',self.end_drag)
        self.area.add_controller(drag)
        if not windowed:
            self.fullscreen()

    def stop(self):
        self.demo.mic.stop()
        self.demo.contact.clear()
        self.demo.dragging=False
        if self.effects:
            self.effects.stop()
            self.effects=None
        if self.link:
            self.link.close()
            self.link=None
        self.demo.sample=Sample()
        self.demo.prev_keys=None
        self.demo.ink.clear()
        self.demo.hold[:]=[False,False]
        self.demo.keys_pull[:]=[0.,0.]
        self.demo.mouse=None
        self.demo.hover=None
        self.drawing=False
        self.device=None
        self.demo.pad_name=''
        self.last=self.due=0.
        self.keys.clear()

    def close_demo(self,*args):
        self.stop()
        return False

    def focus(self,*args):
        if not self.is_active():
            self.stop()
        else:
            self.area.queue_render()

    def attach(self,now):
        self.due=now+1.
        pads=scan()
        if self.link and not any(p.device==self.device for p in pads):
            raise OSError('DualSense отключён')
        if not pads:
            self.demo.offline='Подключи DualSense по Bluetooth или USB'
            return
        pad=next((p for p in pads if p.device==self.device),pads[0])
        if self.link is None:
            try:
                self.link=Link(pad)
            except OSError:
                self.demo.offline='Нет доступа к DualSense. Переподключи геймпад'
                return
            self.received=time.monotonic()
            self.device=pad.device
            self.demo.motion=Motion()
            self.demo.motion.recenter()
            self.demo.mic.prefer_controller=not self.link.bt
            if self.demo.stage==4 and not self.demo.mic.proc:
                self.demo.mic.refresh()
            self.effects=Effects(self.link)
            self.effects.mode=self.demo.mode
            self.effects.start()
            logging.info('DualSense · %s · подключён',pad.transport)
        self.demo.offline=''
        self.demo.pad_name=pad.transport+('  ·  '+pad.panel if pad.panel else '')
        self.due=now+10.

    def frame(self,area,clock):
        if self.demo.done:
            self.close()
            return False
        if not self.is_active():
            return True
        now=time.monotonic()
        dt=min(.05,now-self.last) if self.last else .01
        self.last=now
        try:
            was_mode=self.demo.mode
            if now>=self.due and self.demo.outro is None:
                self.attach(now)
            if self.link:
                samples=list(self.link.samples())
                if samples:
                    self.received=now
                    for sample in samples:
                        self.demo.feed(sample,dt/len(samples))
                        if self.demo.done:
                            break
                elif now-self.received>.55:
                    raise OSError('Нет данных DualSense')
                if self.effects.error:
                    raise OSError(self.effects.error)
            self.demo.tick(dt)
            if self.is_fullscreen() and self.demo.info_age>2.7 and not self.demo.dragging:
                self.demo.hover=None
                self.cursor_name('none')
            if self.effects:
                if was_mode!=self.demo.mode or self.demo.action_age<dt*1.5:
                    self.effects.mode=self.demo.mode
                else:
                    self.demo.mode=self.effects.mode
                if self.demo.done:
                    self.effects.silence()
                else:
                    self.effects.set(*self.demo.output)
        except OSError as err:
            logging.warning('%s',err)
            self.stop()
            self.due=now+1.1
            self.demo.offline='Нет связи с DualSense. Ожидаю подключения'
        except Exception:
            self.fail()
            return False
        area.queue_render()
        return True

    def fail(self):
        logging.exception('Демонстрация DualSense')
        self.stop()
        self.get_application().failed=True
        GLib.idle_add(self.close)

    def render(self,area,context):
        try:
            if self.scene is None:
                ctx=moderngl.create_context(require=330)
                self.scene=Scene(ctx)
                logging.info('OpenGL · %s',ctx.info['GL_RENDERER'])
                self.demo.tick(.001)
            ctx=self.scene.ctx
            current=ctx.detect_framebuffer()
            draw(self.scene,current,self.demo)
        except Exception:
            self.fail()
        return True

    def key(self,obj,key,*args):
        key=Gdk.keyval_to_lower(key)
        if key in self.keys: return True
        self.keys.add(key)
        if key in PULL_KEYS:
            self.demo.hold[PULL_KEYS[key]]=True
        elif Gdk.KEY_1<=key<=Gdk.KEY_5:
            self.demo.go(key-Gdk.KEY_1)
        elif key==Gdk.KEY_F11:
            if self.is_fullscreen(): self.unfullscreen()
            else: self.fullscreen()
        else:
            action={Gdk.KEY_Escape:'quit',Gdk.KEY_Return:'next',Gdk.KEY_Right:'next',
                    Gdk.KEY_Left:'back',Gdk.KEY_BackSpace:'back',Gdk.KEY_space:'action',
                    Gdk.KEY_s:'audio',Gdk.KEY_Cyrillic_yeru:'audio',Gdk.KEY_F1:'help',
                    Gdk.KEY_m:'source',Gdk.KEY_Cyrillic_softsign:'source',Gdk.KEY_Tab:'style'}.get(key)
            if not action: return False
            self.demo.action(action)
        return True

    def release_key(self,obj,key,*args):
        key=Gdk.keyval_to_lower(key)
        self.keys.discard(key)
        if key in PULL_KEYS:
            self.demo.hold[PULL_KEYS[key]]=False

    def coords(self,x,y):
        w,h=self.area.get_width(),self.area.get_height()
        s,_=framing(w,h)
        return (x-w/2)/s+640,(y-h/2)/s+360

    def cursor_name(self,name):
        if name!=self.cursor:
            self.cursor=name
            self.area.set_cursor_from_name(name)

    def motion(self,obj,x,y):
        if self.demo.sample.fingers:
            return
        self.demo.info_age=0.
        xy=self.coords(x,y)
        self.demo.hover=button_at(self.demo,*xy)
        pad=self.demo.stage==2 and hit_pad(self.demo,*xy)
        self.cursor_name('pointer' if self.demo.hover is not None else 'crosshair' if pad else 'default')

    def leave(self,*args):
        self.demo.hover=None

    def begin_drag(self,obj,x,y):
        self.start_xy=x,y
        self.drawing=self.demo.dragging=False
        if self.demo.sample.fingers:
            return
        xy=self.coords(x,y)
        action=button_at(self.demo,*xy)
        if action is not None:
            if isinstance(action,int): self.demo.go(action)
            else: self.demo.action(action)
            return
        uv=hit_pad(self.demo,*xy) if self.demo.stage==2 else None
        if uv is not None:
            self.drawing=True
            self.demo.pointer(uv)
        elif 168<xy[1]<650:
            self.demo.dragging=True
            self.from_orbit=self.demo.orbit[:]

    def drag(self,obj,dx,dy):
        if self.drawing and self.demo.stage==2:
            x,y=self.start_xy
            self.demo.pointer(hit_pad(self.demo,*self.coords(x+dx,y+dy)))
        elif self.demo.dragging:
            self.demo.orbit=[self.from_orbit[0]+dy*5/self.area.get_height(),
                             self.from_orbit[1]+dx*9/self.area.get_width()]

    def end_drag(self,*args):
        if self.drawing:
            self.demo.pointer(None)
        self.drawing=self.demo.dragging=False


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--windowed',action='store_true')
    parser.add_argument('--stage',type=int,choices=range(1,6),default=1)
    args=parser.parse_args()
    logging.basicConfig(level=logging.INFO,format='%(message)s')
    app=Gtk.Application(application_id=ID)
    app.failed=False
    def activate(app):
        win=app.get_active_window() or Window(app,args.stage-1,args.windowed)
        win.present()
    def close():
        win=app.get_active_window()
        if win: win.close()
        app.quit()
        return False
    app.connect('activate',activate)
    for sig in (signal.SIGTERM,signal.SIGINT):
        GLibUnix.signal_add(GLib.PRIORITY_DEFAULT,sig,close)
    rc=app.run([sys.argv[0]])
    return 1 if app.failed else rc


if __name__=='__main__':
    sys.exit(main())
