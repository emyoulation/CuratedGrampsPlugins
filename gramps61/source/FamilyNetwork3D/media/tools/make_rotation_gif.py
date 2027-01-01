import gi; gi.require_version("Gtk","3.0"); gi.require_version("Gdk","3.0")
import sys,os,time,random,types; sys.dont_write_bytecode=True
T=os.environ["TMPDIR"]; sys.path.insert(0,T+"/p3")
from gi.repository import Gtk,Gdk,GLib
print("display",Gdk.Display.get_default())
import cairo, FamilyNetwork as F, FamilyNetwork3D as D
from gramps.gen.db.utils import make_database
from gramps.plugins.importer.importxml import importData
from gramps.cli.user import User
sys.stdout.flush(); so=os.dup(1); os.dup2(os.open(os.devnull,1),1)
db=make_database("sqlite"); db.load(":memory:"); importData(db,"/usr/share/doc/gramps/example/gramps/example.gramps",User())
sys.stdout.flush(); os.dup2(so,1)
from gramps.gen.plug import Gramplet
class UI:
    act={"Family":None,"Person":None}
    def get_active(s,t,g=0): return s.act[t]
    def set_active(s,h,t,g=0): s.act[t]=h; print("set_active",t)
    def __getattr__(s,n): return lambda *a,**k:None
ui=UI()
fam=db.get_family_from_gramps_id("F0017") or next(db.iter_families())
big=max(db.iter_families(),key=lambda f:len(f.get_child_ref_list())); fam=big
ui.act["Family"]=fam.handle; ui.act["Person"]=fam.get_father_handle()
ds=types.SimpleNamespace(db=db,is_open=lambda:True,connect=lambda *a:1,disconnect=lambda *a:None)

E=types.SimpleNamespace
alloc=E(width=900,height=560)
area=E(get_allocation=lambda:alloc,queue_draw=lambda:None,grab_focus=lambda:None,get_window=lambda:None,get_toplevel=lambda:None)
class G(D.FamilyNetwork3D):
    def __init__(s): pass
    def get_active(s,t): return ui.act[t]
    def show_details(s): pass
    def busy(s): pass
g=G(); g.dbstate=ds; g.uistate=ui; g.area=area; g.nodes={}; g.edges=[]; g.moves=[]; g.moves_center=None; g.locked=None; g.busy_id=0
g.press=None; g.dragged=False; g.hover=None; g.grabbed=None; g.scale=1; g.tx=g.ty=0; g.on_resize="fit"; g.need_fit=False; g.drawn_in=None; g.broken=None; g.ancestry=set()
g.lives={}; g.weddings={}; g.turn,g.tilt,g.roll=D.VIEWS["top"]; g.pivot=g.last=None; deg=[1]
g.spin=E(get_value=lambda:deg[0]); g.status=E(set_text=lambda t:None,set_tooltip_text=lambda t:None)
g.counts=E(set_visible_child_name=lambda n:None); g.progress=E(set_fraction=lambda f:None); g.pages=[]; g.drawn_limit=None; g.axis_edges=set()
def make():
    for _slice in g.main(): pass  # Family Network 0.0.8 and later draw in slices
make()

g.pivot=None; g.turned=False; g.wait_ctrl=False; g.last=None; g.axis_edges=getattr(g,"axis_edges",set()); g.turn,g.tilt,g.roll=D.VIEWS["top"]; make()
class Style:
    def get_color(s,*a): return Gdk.RGBA(0,0,0,1)
    def lookup_color(s,*a): return True,Gdk.RGBA(1,1,1,1)
area.get_style_context=lambda:Style(); area.get_allocated_width=lambda:900; area.get_allocated_height=lambda:560
def shot(name,cls=None):
    s=cairo.ImageSurface(cairo.FORMAT_RGB24,900,560); cr=cairo.Context(s); cr.set_source_rgb(1,1,1); cr.paint()
    t=time.perf_counter(); (cls or type(g)).cb_draw(g,area,cr); t=time.perf_counter()-t
    if name: s.write_to_png(f"{T}/{name}.png")
    return t,bytes(s.get_data())
S=Gdk.ModifierType; BP=Gdk.EventType.BUTTON_PRESS; C=S.CONTROL_MASK; B=S.BUTTON1_MASK
def ev(x,y,state=0,**k): return E(x=x,y=y,x_root=x,y_root=y,state=S(state),**k)

print()
f17=db.get_family_from_gramps_id("F0017"); ui.act["Family"]=f17.handle; make()


ui.act["Person"]=f17.get_father_handle(); 

import math
def ease(a,b,n): return [a+(b-a)*(1-math.cos(math.pi*i/n))/2 for i in range(1,n+1)]
path=[(0.,90.)]*12
path+=list(zip(ease(0,40,30),ease(90,25,30)))
path+=list(zip(ease(40,320,84),[25.]*84))
path+=list(zip(ease(320,360,24),ease(25,0,24)))+[(360.,0.)]*14
path+=list(zip([360.]*28,ease(0,90,28)))
def view(turn,tilt): g.turn,g.tilt,g.roll=(0. if turn==360 else turn),tilt,0.
least=9
for v in path:
    view(*v); g.fit(); least=min(least,g.scale)
g.scale=least; g.hover=None; g.need_fit=False
for i,v in enumerate(path): view(*v); shot("fr/%03d"%i)
print("frames",len(path),"scale",round(least,2))
