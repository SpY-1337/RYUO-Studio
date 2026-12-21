"""Build original layered Valve-family illustrations; no extracted game assets."""
import json
from pathlib import Path


def shape(op,p,color,**kw):return dict(op=op,p=p,color=color,**kw)
def rect(x,y,w,h,c,**kw):return shape('rect',[x,y,w,h],c,**kw)
def poly(points,c,**kw):return shape('poly',points,c,**kw)
def ellipse(x,y,rx,ry,c,**kw):return shape('ellipse',[x,y,rx,ry],c,**kw)
def line(x,y,xx,yy,c,**kw):return shape('line',[x,y,xx,yy],c,**kw)
def text(s,x,y,size,c,**kw):return shape('text',[x,y,size],c,text=s,**kw)
def layer(shapes,dx=0,dy=0,period=31,phase=0,opacity=1,pulse=0):return dict(x=0,y=0,dx=dx,dy=dy,period=period,phase=phase,opacity=opacity,pulse=pulse,shapes=shapes)
def dust(color,vertical=False):
    return layer([ellipse((i*173+83)%2300,(i*137+49)%1080,1+i%3,1+i%3,color,a=.12+i%4*.045) for i in range(28)],dx=110,dy=-65 if vertical else 18,period=53,phase=.3)
def skyline(color,windows=False):
    shapes=[]
    for i in range(18):
        x=i*140-70;h=220+(i*89)%250;shapes.append(rect(x,790-h,117,h,color))
        if windows:
            for j in range(3):shapes.append(rect(x+20+j*26,810-h,7,55,'#b7d7cc',a=.12))
    return shapes


scenes={}
def add(key,title,sky,layers):scenes['valve-'+key]=dict(title=title,sky=sky,layers=layers)

# Black Mesa: recessed laboratory door, gantry, hazard stripes and Lambda glass.
lab=[rect(0,140,2240,700,'#17272a'),rect(0,175,2240,30,'#37464b'),rect(0,720,2240,33,'#4b4e40')]
for x in range(-20,2400,240):lab.extend([rect(x,120,15,660,'#0c171e'),rect(x+18,214,2,465,'#9ccdc0',a=.12)])
door=[poly([1280,220,1740,220,1840,350,1840,830,1210,830,1210,340],'#101c23'),rect(1300,275,385,500,'#273b3a'),rect(1485,275,7,500,'#86ad8e',a=.35)]
for x in range(1220,1850,65):door.append(poly([x,795,x+30,795,x+5,835,x-25,835],'#dba84f',a=.55))
add('half-life','Half-Life / Black Mesa',['#10252c','#071214'],[layer(lab,dx=3),layer(door,dx=7,dy=2),layer([ellipse(1490,490,210,270,'#84aa51',a=.07),ellipse(1490,490,170,230,'#8debc7',a=.05)],opacity=.8,pulse=.15,period=10),layer([ellipse(1550,530,148,148,'#e1aa4c',a=.3,stroke=True,width=7),text('λ',1555,628,300,'#f3b756',a=.7),text('BLACK MESA',1550,746,26,'#b1c9ba',a=.6)],dx=7,dy=2),dust('#c3ddb0',True)])

# City 17: overlapping rooftops, the Citadel and a drifting scanner light.
citadel=[poly([1450,780,1500,105,1520,38,1550,155,1595,0,1630,780],'#314959'),poly([1550,780,1555,175,1595,0,1582,780],'#689198',a=.5)]
for i in range(16):citadel.append(line(1495,210+i*31,1615,195+i*34,'#83bfbd',a=.2,width=2))
add('half-life2','Half-Life 2 / City 17',['#35515c','#0b171c'],[layer(skyline('#263b45'),dx=3,dy=1),layer(citadel,dx=5,dy=2),layer(skyline('#122830',True),dx=10,dy=2),layer([ellipse(1660,280,65,20,'#d6dba5',a=.13),ellipse(1660,280,11,7,'#daf3d0',a=.65),poly([1660,290,1430,850,1870,850],'#e4e8b7',a=.035)],dx=90,dy=35,period=32),layer([text('λ²',1500,615,175,'#e4ac59',a=.58),text('CITY 17',1500,675,27,'#c2d2cf',a=.65)],dx=5,dy=2),dust('#c4d2c0')])

# Counter-Strike: layered sandstone arches, crates, wires and drifting dust.
wall=[rect(0,260,2240,530,'#594c3a'),rect(0,210,2240,40,'#a48a5b'),rect(1270,265,570,520,'#8a734f'),poly([1250,265,1450,175,1800,175,1855,265],'#ae9565'),rect(1410,450,260,340,'#1b282b'),ellipse(1540,450,130,150,'#1b282b'),rect(1410,450,260,340,'#172226')]
for y in range(300,780,66):wall.append(line(1280,y,1830,y,'#c8ae77',a=.18,width=2))
crates=[]
for x,y in [(1130,700),(1770,670),(1920,730)]:crates.extend([rect(x,y,150,170,'#5a4d34'),rect(x+12,y+12,126,146,'#6e6040'),line(x+12,y+12,x+138,y+158,'#a6925b',a=.5,width=7),line(x+138,y+12,x+12,y+158,'#332b20',a=.8,width=6)])
add('counter-strike','Counter-Strike / Courtyard',['#607078','#302d24'],[layer([ellipse(1880,140,135,135,'#d6ba74',a=.13)],dx=2),layer(wall,dx=5),layer(crates,dx=13,dy=2),layer([line(0,90,2240,185,'#1a262c',width=3),text('B',1750,590,100,'#b34d35',a=.65),text('COUNTER',1525,320,35,'#ede0bb',a=.7),text('STRIKE',1525,365,46,'#ede0bb',a=.7)],dx=5),dust('#ead29c')])

# Aperture: modular chamber with contrasting portal ellipses and a companion cube.
panels=[]
for row in range(5):
    for col in range(12):panels.extend([rect(col*200-50,row*180+100,194,174,'#536269' if (row+col)%4 else '#738087'),rect(col*200-47,row*180+103,188,2,'#b4ced1',a=.25)])
portals=[ellipse(1400,490,94,242,'#279fd6',a=.18),ellipse(1400,490,77,220,'#06354f'),ellipse(1400,490,85,232,'#78d5f0',a=.8,stroke=True,width=9),ellipse(1760,520,80,216,'#df8944',a=.18),ellipse(1760,520,64,196,'#593516'),ellipse(1760,520,73,207,'#efac66',a=.85,stroke=True,width=8)]
cube=[poly([1500,710,1600,660,1700,710,1600,765],'#9aabad'),poly([1500,710,1600,765,1600,875,1500,817],'#677b81'),poly([1600,765,1700,710,1700,817,1600,875],'#8c9b9e'),ellipse(1649,789,23,29,'#b78d9f',a=.7),text('APERTURE',1560,235,33,'#d0e7e9',a=.8)]
add('portal','Portal / Test chamber',['#172b36','#101c24'],[layer(panels,dx=3),layer(portals,dx=5,dy=3,period=12,opacity=.87,pulse=.1),layer(cube,dx=11,dy=5,period=17),dust('#8fd6e9')])

# Team Fortress: opposing painted bases with a warm, graphic silhouette.
tf=[rect(940,350,500,460,'#733c32'),poly([910,350,1190,190,1470,350],'#9c6551'),rect(1630,330,540,480,'#335c6d'),poly([1600,330,1900,180,2200,330],'#618490'),rect(1090,540,170,270,'#2b2726'),rect(1790,515,190,295,'#1c303e')]
for x in range(985,1430,80):tf.append(rect(x,420,44,64,'#efc58b',a=.2))
for x in range(1685,2160,80):tf.append(rect(x,410,44,64,'#b8d6d7',a=.22))
add('team-fortress','Team Fortress / Frontline',['#4d5d69','#222729'],[layer([ellipse(1550,100,190,190,'#eac092',a=.15)],dx=2),layer(tf,dx=7,dy=2),layer([ellipse(1520,570,125,125,'#252f31',a=.7),ellipse(1520,570,93,93,'#dba77c',a=.7,stroke=True,width=18),rect(1506,480,28,180,'#dba77c',a=.75),rect(1430,556,180,28,'#dba77c',a=.75),text('RED',1190,485,48,'#e3bb96',a=.6),text('BLU',1900,480,48,'#bdd7dc',a=.6)],dx=7,dy=2),layer([ellipse(1160,220,100,70,'#b5afa0',a=.08),ellipse(1220,130,145,90,'#b5afa0',a=.05)],dx=35,dy=-30,period=37),dust('#dcc4a8')])

# Left 4 Dead: rain-swept city, emergency lights and low fog.
street=skyline('#142d29',True)+[poly([0,1080,1150,680,1680,680,2240,1080],'#0a1515'),rect(1525,200,205,500,'#172522'),text('MOTEL',1630,300,50,'#a64a3e',a=.65),text('LEFT 4 DEAD',1530,620,48,'#b8c6a0',a=.65)]
rain=[line((i*133)%2300,(i*157)%1080,(i*133)%2300-30,(i*157)%1080+130,'#7aada4',a=.11,width=2) for i in range(30)]
add('left4dead','Left 4 Dead / Last stand',['#263e37','#061614'],[layer([ellipse(1530,180,160,160,'#a6ba93',a=.1)],dx=3),layer(street,dx=6),layer([ellipse(1350,850,500,70,'#a7c1ac',a=.07),ellipse(1830,720,400,90,'#a7c1ac',a=.05)],dx=65,dy=8,period=38),layer([ellipse(1720,720,120,50,'#dd4935',a=.1),ellipse(1290,735,100,40,'#5c97af',a=.09)],period=9,opacity=.65,pulse=.15),layer(rain,dx=-40,dy=60,period=8),dust('#9ea998')])

# Day of Defeat: European roofs, church tower and drifting smoke.
town=[]
for i in range(11):
    x=i*225-90;y=390+(i%3)*55;c=['#6b6d61','#766c5c','#596463'][i%3];town.extend([rect(x,y,210,450,c),poly([x-12,y,x+105,y-120,x+222,y],'#3d4342')])
    for j in range(3):town.append(rect(x+35+j*55,y+70,23,63,'#14232b',a=.8))
town.extend([rect(1510,170,130,610,'#65716e'),poly([1490,170,1575,40,1660,170],'#2e4148'),ellipse(1575,245,33,33,'#b5b09a',a=.65),line(1575,245,1575,220,'#293534',width=4)])
add('day-of-defeat','Day of Defeat / Town',['#72868a','#263739'],[layer(town,dx=7,dy=2),layer([ellipse(1720,250,230,100,'#a5aaa0',a=.1),ellipse(1850,160,300,150,'#abb3a8',a=.07)],dx=50,dy=-25,period=41),layer([text('DAY OF',1450,530,36,'#d4c9a6',a=.6),text('DEFEAT',1450,590,54,'#d4c9a6',a=.6)],dx=7,dy=2),dust('#d1c8b0')])

# Dota: opposing groves and a central ancient crystal.
trees=[]
for i in range(18):
    x=i*140-80;h=180+(i*63)%240;trees.extend([rect(x+40,760-h,16,h,'#1d3430'),poly([x-15,780-h,x+48,550-h,x+130,780-h],'#284a42' if i<10 else '#3e343a')])
crystal=[poly([1510,760,1430,510,1540,310,1640,515,1590,760],'#3c8d83'),poly([1540,310,1530,760,1590,760,1640,515],'#a1d8bf',a=.45),ellipse(1540,815,220,40,'#477b67',a=.35),text('DOTA',1540,980,43,'#c4b19c',a=.7)]
add('dota','Dota / The ancients',['#18313a','#0a171b'],[layer(trees,dx=8,dy=2),layer(crystal,dx=7,dy=5,period=21),layer([ellipse(1540,520,180,230,'#79c9ad',a=.06)],period=13,opacity=.8,pulse=.15),dust('#9fd7b0',True)])

# Alien Swarm: perspective facility, moving alarm illumination, scan motes.
facility=[poly([0,0,2240,0,1750,360,550,360],'#263c43'),poly([0,1080,550,650,1750,650,2240,1080],'#162a2e'),rect(550,360,1200,290,'#0e2428')]
for i in range(8):facility.extend([line(i*320,0,550+i*170,360,'#7aa598',a=.18,width=3),line(i*320,1080,550+i*170,650,'#7aa598',a=.18,width=3)])
add('alien-swarm','Alien Swarm / Facility',['#0a2027','#071418'],[layer(facility,dx=4),layer([rect(1360,350,330,440,'#293f3f'),rect(1395,395,260,355,'#0b2427'),text('ALIEN',1525,510,44,'#abc0a5',a=.8),text('SWARM',1525,570,54,'#abc0a5',a=.8),rect(1395,620,260,5,'#a7cd91',a=.6)],dx=9,dy=2),layer([poly([1500,300,1180,850,1890,850],'#c8cc9b',a=.035),ellipse(1500,300,38,14,'#d4dfb0',a=.5)],dx=100,dy=5,period=32),dust('#b9cf9f',True)])

# Ricochet: suspended arena plates and softly drifting energy discs.
arena=[]
for i in range(9):
    x=120+i*245;y=670+(i%3)*70
    arena.extend([poly([x-100,y,x,y-48,x+100,y,x,y+48],'#284452'),poly([x-100,y,x,y+48,x,y+70,x-100,y+22],'#122a38'),poly([x,y+48,x+100,y,x+100,y+22,x,y+70],'#1e343f'),ellipse(x,y,55,24,'#64c6dc',a=.45,stroke=True,width=3)])
add('ricochet','Ricochet / Floating arena',['#17203d','#070f1c'],[layer(arena,dx=7,dy=5,period=25),layer([ellipse(1500,500,85,27,'#8fe7e7',a=.8,stroke=True,width=6),ellipse(1500,500,58,18,'#da7cb8',a=.35),text('RICOCHET',1530,330,47,'#a2dce1',a=.7)],dx=100,dy=50,period=14),dust('#9dbbdf')])

# Deathmatch Classic: stone keep, recessed arch and warm lava reflection.
keep=[rect(1180,280,640,550,'#413f3c'),rect(1110,190,140,640,'#51504a'),rect(1750,190,140,640,'#51504a'),ellipse(1500,500,115,130,'#101b21'),rect(1385,500,230,330,'#101b21')]
for x in list(range(1110,1250,40))+list(range(1750,1890,40)):keep.append(rect(x,155,22,40,'#686358'))
for y in range(330,800,65):keep.append(line(1190,y,1810,y,'#aba28d',a=.15,width=2))
add('deathmatch','Deathmatch Classic / Keep',['#362e32','#151a21'],[layer(keep,dx=6,dy=2),layer([ellipse(1500,910,800,90,'#ae592e',a=.25),ellipse(1510,910,600,45,'#e2a353',a=.1)],period=12,opacity=.85,pulse=.1),layer([text('DEATHMATCH',1500,375,36,'#bcb29b',a=.6),text('CLASSIC',1500,430,45,'#d8b47c',a=.7)],dx=6,dy=2),dust('#dba364',True)])

output=Path(__file__).resolve().parents[1]/'ui/valve-scenes.json'
output.write_text(json.dumps(dict(version=1,width=2240,height=1080,scenes=scenes),ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')
print('Original procedural scenes:',len(scenes),'catalog bytes:',output.stat().st_size)
