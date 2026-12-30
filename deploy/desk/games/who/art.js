// Inline art stays inside the who page. No network requests or external fonts.
const picture=(body,bg='#fff3dc')=>`<svg class="art" aria-hidden="true" viewBox="0 0 64 64" stroke="#27243b" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><circle cx="32" cy="33" r="29" fill="${bg}" stroke="none"/>${body}</svg>`
const pathArt=(d,c='none')=>`<path d="${d}" fill="${c}"/>`
const dotArt=(x,y,r,c='#29263d')=>`<circle cx="${x}" cy="${y}" r="${r}" fill="${c}"/>`
const boxArt=(x,y,w,h,c,r=4)=>`<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" fill="${c}"/>`
function homeCards(){
 const P=pathArt,C=dotArt,R=boxArt
 const aqua='#6edaca',pink='#ff8e82',blue='#83bcff',sun='#ffce50',milk='#fffaf2',wood='#da9262',lilac='#beadff'
 const screen=R(7,11,50,33,blue)+R(12,16,40,23,milk)+P('M19 28l7-7m-2 12 10-10')
 const cup=P('M14 20h33v20q0 13-16 13T14 40Z',milk)
 const steam=P('M23 15q-4-4 0-9m10 9q-4-4 0-9')
 const handle=P('M47 25q19 0 7 15l-7 2')
 const feet=P('M16 48v7m32-7v7')
 const cards=[
 ['冰箱',R(15,5,34,54,aqua)+P('M15 25h34M22 13v6m0 13v10')+R(34,10,9,8,sun,1)],
 ['洗衣机',R(11,6,42,52,milk)+P('M11 18h42M18 12h8')+C(44,12,2,pink)+C(32,36,14,blue)+P('M22 37q5-4 10 0t10 0')],
 ['微波炉',R(4,15,56,34,sun)+R(10,21,32,22,milk)+C(51,25,3,pink)+C(51,39,3,milk)+P('M16 36h20')],
 ['电饭锅',R(9,19,46,33,pink,11)+P('M9 30h46M23 19v-6h18v6')+R(24,35,16,10,milk)+C(32,40,2,aqua)],
 ['烤面包机',P('M17 31V19Q8 5 27 9Q44 5 38 20V31Z',wood)+R(8,24,44,28,aqua,8)+P('M52 33h7m-4 0v10M16 32h18')+C(42,44,3,milk)],
 ['电风扇',P('M28 41h8l4 12H24Z',milk)+R(16,52,32,6,blue)+C(32,25,21,milk)+P('M32 25Q14 5 34 9Q43 14 32 25Q59 17 46 34Q38 39 32 25Q24 51 17 32Q16 24 32 25',aqua)+C(32,25,4,sun)],
 ['空调',R(4,10,56,26,milk,6)+R(10,27,44,8,blue)+P('M43 18h9M21 42q0 12-9 9m20-9v14m11-14q0 12 9 9')],
 ['电视机',screen+P('M23 44l-9 9m27-9 9 9M25 11l-8-7m22 7 8-7')],
 ['显示器',screen+P('M26 44h12l2 9H24Z',lilac)+P('M16 54h32')],
 ['音箱',R(15,5,34,54,wood)+C(32,18,7,milk)+C(32,41,12,lilac)+C(32,41,4)],
 ['台灯',P('M27 30 17 40l12 14M26 17 15 7')+R(12,52,35,6,aqua)+C(40,30,8,sun)+P('M19 23 31 9q18-3 21 14L32 39Z',pink)],
 ['吸尘器',P('M40 38Q59 4 38 9Q27 9 22 27L12 48')+R(24,32,34,20,blue,10)+C(43,49,7,milk)+R(4,46,18,8,sun)],
 ['沙发',R(9,13,46,31,lilac,9)+P('M32 15v21')+feet+P('M6 32q6-10 12 0v6h28v-6q6-10 12 0v16H6Z',pink)],
 ['衣柜',R(10,5,44,49,wood)+P('M32 5v49M26 25v8m12-8v8M16 54v5m32-5v5')],
 ['书架',R(9,6,46,51,wood,1)+R(14,11,36,18,milk,1)+R(14,34,36,18,milk,1)+P('M17 28V14h7v14m3 0V16l7-1 3 13M21 51V39h14v12',aqua)+P('M41 51V37')],
 ['窗帘',R(11,12,42,39,blue,0)+P('M32 12v39M11 32h42M4 9h56')+P('M8 10h18q0 17-10 24l6 20H7ZM56 10H38q0 17 10 24l-6 20h15Z',pink)],
 ['浴缸',P('M12 31V14q5-12 14 0v4M7 31h50l-6 16q-2 5-9 5H22q-7 0-9-5Z',blue)+R(4,26,56,7,milk)+C(39,18,5,aqua)+C(49,10,3,milk)],
 ['马桶',R(7,7,15,26,aqua)+P('M11 33h45Q55 44 42 46l4 11H20l5-12Q15 44 11 33Z',milk)+R(22,27,35,6,blue)],
 ['镜子',R(28,42,8,17,pink)+C(32,24,20,pink)+C(32,24,15,blue)+P('M23 25l9-9m-4 16 11-11')],
 ['吹风机',P('M26 31 38 52l-11 6-12-29Z',pink)+P('M21 9 50 17v12L21 37A14 14 0 0 1 21 9Z',lilac)+C(21,23,8,milk)+P('M55 19h5m-5 8h5')],
 ['水杯',cup+handle+P('M20 26v13')+steam],
 ['保温瓶',R(22,5,20,12,blue)+R(17,15,30,44,aqua,9)+P('M17 28h30M24 35v14')],
 ['平底锅',P('M35 27 54 8q6-4 6 3L41 33Z',wood)+C(24,39,20,lilac)+C(24,39,15,milk)+C(24,39,6,sun)],
 ['汤锅',R(10,25,44,28,aqua,8)+R(7,20,50,7,milk)+P('M4 32h6m44 0h6')+steam],
 ['菜刀',P('M5 16h36v26H5Z',blue)+R(41,16,19,9,wood)+C(12,23,2,milk)+P('M6 36h34')],
 ['砧板',R(7,17,50,37,wood,7)+R(24,7,16,10,sun)+P('M14 29h21M26 41h22M14 36h6')],
 ['漏勺',P('M30 30 52 7l5 5-22 24',pink)+C(23,40,17,blue)+P('M16 36h1m6-5h1m6 6h1m-8 5h1m5 5h1m-14-2h1')],
 ['饭碗',P('M9 28h46Q53 49 32 49T9 28Z',blue)+R(23,49,18,5,milk)+P('M9 28Q11 16 21 17Q31 4 42 17Q53 16 55 28Z',milk)],
 ['花瓶',P('M32 34 20 14m13 19 9-22')+C(19,14,8,pink)+C(43,11,7,sun)+P('M22 27h20q-6 7 1 13t-1 17H22q-8-10-1-17t1-13Z',aqua)+P('M18 46h28')],
 ['垃圾桶',P('M12 20h40l-5 37H17Z',aqua)+R(8,14,48,7,milk)+R(24,7,16,7,sun)+P('M25 29v18m14-18v18')],
 ['晾衣架',P('M24 15a8 8 0 1 1 10 8v6L6 44q-4 6 4 6h44q8 0 4-6L34 29',sun)],
 ['熨斗',P('M6 46Q15 25 50 27L58 46Z',pink)+P('M23 30Q24 4 48 18l2 9M6 49h52')+C(42,37,3,milk)]
 ]
 return cards.map(([name,art])=>[picture(art),name])
}

// Four silhouettes and eight signature accessories, with independent colour palettes.
function heroCards(){
 const P=pathArt,C=dotArt,R=boxArt
 const names=[
  '火焰王子 月夜猫侠 云朵法师 青竹剑客 星海船长 飞行少女 蜜糖兔仙 雷电骑士',
  '冰雪女王 火花猫娘 森林女巫 白羽忍者 珊瑚海盗 机械博士 雪绒兔侠 烈焰战神',
  '翡翠公主 星尘猫王 魔药学徒 红莲武士 冰川水手 沙漠飞侠 桃花兔姬 风暴守卫',
  '紫晶国王 森林猫妖 熔岩术士 蓝影刺客 黑帆船长 蒸汽工匠 薄荷兔精 月光骑士'
 ].join(' ').split(' ')
 const colors=['#fa7051','#7964e9','#50bfa5','#55bfea','#ed77aa','#ffb942','#af94fa','#657cbd']
 const hair=['#78364c','#29425d','#fff1c5','#512f58','#672c58','#934329','#f7dfec','#353454']
 return names.map((name,i)=>{
  const style=i>>3,role=i%8,color=colors[[0,1,3,2,7,5,4,6,3,0,2,6,4,1,7,5,2,6,1,0,3,5,4,7,1,2,0,3,7,5,6,4][i]]
  const gold='#ffda57',white='#fff9e9',black='#322842',h=hair[(role+3*style)%8]
  const skin=['#ffddbf','#ffedda','#eeb17d','#ffcfac'][(style+role)%4]
  const back=[
   P('M10 39 4 25l10 1L9 14l15 4 4-12 9 9 12-6-1 12 10 2-5 18Z',h),
   P('M8 53 12 29Q15 8 32 11Q55 10 54 37l4 16Z',h),
   C(12,26,10,h)+C(52,26,10,h)+C(32,29,21,h),
   P('M8 50Q6 18 20 16Q10 4 33 5L29 12Q62 6 55 50Z',h)
  ][style]
  const fringe=[
   'M12 34Q12 13 32 15T52 34L40 25 39 31 28 25 20 32 21 26Z',
   'M12 36Q10 11 32 14T52 36L44 30H22L20 25 18 31Z',
   'M12 38Q10 12 32 14T52 36L41 26 37 32 32 26 25 32 21 27Z',
   'M12 35Q11 8 37 14Q53 15 52 36L40 24Q36 32 25 33L29 27Z'
  ][style]
  const hat=[
   P('M16 23 12 7l12 7 8-12 8 12L52 7l-4 16Z',gold)+C(32,16,4,color),
   P('M12 27 8 5Q20 8 26 18M52 27 56 5Q44 8 38 18',color)+P('M14 14l3 5m33-5-3 5'),
   P('M14 23 31 3l16 6-9 4 11 10Z',color)+R(6,20,52,7,color)+C(32,22,4,gold),
   P('M13 23 3 15l5 14-5 5 14-3',color)+R(11,19,42,9,color)+P('M25 24l7-6 7 6-7 6Z',white),
   P('M13 24 3 11Q15 17 22 9Q32 0 42 9Q49 17 61 11L51 24Z',color)+C(32,14,6,white)+P('M32 11v7m-3-4h6'),
   R(10,17,44,9,color)+C(22,19,9,gold)+C(42,19,9,gold)+C(22,19,5,'#89eaff')+C(42,19,5,'#89eaff'),
   P('M18 22Q2-4 17 3Q24 6 27 20M37 20Q48-9 54 6Q55 13 46 22',white)+P('M16 9l5 8m26-8-5 8'),
   P('M10 33Q8 12 32 10Q56 12 54 33L32 23Z',color)+P('M32 30 12 12l15 5 5-15 5 15 15-5Z',gold)
  ][role]
  const eye=x=>C(x,37,3.5,black)+`<circle cx="${x-1}" cy="35.5" r="1.4" stroke="none" fill="white"/>`
  const art=back+P('M14 60Q16 47 32 47T50 60',color)+C(32,33,19,skin)+P(fringe,h)+eye(24)+eye(40)+
   P(style%2?'M28 44q4 5 8 0Z':'M29 44q3 2 6 0',white)+P('M24 52l8 8 8-8',white)+hat+
   (role===4?P('M15 28 41 36')+C(40,37,6,black):role===3?P('M15 41Q32 37 49 41Q32 64 15 41Z',color):'')
  return [picture(art,color+'40'),name]
 })
}

// Efilheim, EverFace (CC0) https://efilheim.itch.io/everface
// Frame the individual faces from the original public showcase via CSS.
function pixelCards(){
 const frames=[[4,73],[136,74],[266,71],[387,71],[513,70],[9,194],[517,193],[7,319],[139,318],[261,318],[386,318],[512,318]]
 return '黑发游侠 赤盔卫士 银环斥候 长发剑士 蓝冠祭司 金发王子 白面精灵 青发少年 暗夜忍者 光头拳手 宝石长老 绿帽猎人'.split(' ').map((name,i)=>{
  const [x,y]=frames[i],size=112
  return [`<i class="pixelFace" aria-hidden="true" style="background-position:${100*x/(630-size)}% ${100*y/(500-size)}%"></i>`,name]
 })
}
function numberCards(){
 return Array.from('一二三四五六七八九十',(name,i)=>{
  const tint=['#ffe48a','#b9f3db','#e1ccff','#ffd0bf'][i%4]
  return [picture(boxArt(6,8,52,48,tint,12)+`<text x="32" y="44" fill="#29263d" stroke="none" font-size="33" font-family="Arial,sans-serif" text-anchor="middle" font-weight="900">${i+1}</text>`),name]
 })
}

// Classical literature and folklore. Objects hint at the names without movie designs.
function classicCards(){
 const P=pathArt,C=dotArt,R=boxArt
 const red='#fa6761',gold='#ffca47',jade='#55d7bb',white='#fffdf5',sky='#89cafe',ink='#423954'
 const fan=P('M30 48Q0 29 21 15Q27 3 33 13Q46 1 48 19Q64 28 36 48Z',white)+P('M29 57 38 17M34 32l-9-10M33 40l13-13')
 const blade=P('M18 40 43 9 56 6 53 19 24 45Z',sky)+P('M12 34 31 50M19 43 9 54')
 const bow=P('M14 12Q55 5 51 51L14 12Z',gold)+P('M10 54 54 10m-11 2 12-3-3 11')
 const crown=P('M10 44 6 17 21 28 32 8 43 28 58 17 54 44Z',gold)+R(10,43,44,8,red)
 const moon=C(32,32,23,gold)
 const book=R(11,10,42,44,jade)+P('M20 10v44M8 19h8M8 31h8M8 43h8')+R(37,15,10,25,white,1)
 const hat=P('M8 39 17 18Q32 8 47 18L56 39Z',ink)+R(4,38,56,9,ink)
 const flame=P('M32 56Q5 52 16 20L24 30Q33 24 31 4Q67 40 41 54Z',red)+P('M31 55Q20 45 34 32Q47 51 31 55',gold)
 const cards=[
 ['孙悟空',P('M7 49 49 7 56 14 14 56Z',red)+P('M7 49 16 40 23 47 14 56ZM40 16 49 7 56 14 47 23Z',gold)],
 ['猪八戒',R(29,18,6,40,gold)+R(8,12,48,7,sky)+Array.from({length:9},(_,i)=>P('M'+(8+i*6)+' 12v-6')).join('')],
 ['唐僧',crown+C(32,31,6,red)],
 ['沙僧',Array.from({length:12},(_,i)=>C(32+21*Math.sin(i*Math.PI/6),30+21*Math.cos(i*Math.PI/6),5,i===0?gold:ink)).join('')],
 ['白龙马',P('M16 55 29 35 13 41 6 33 24 15 25 5 36 14Q56 13 56 55Z',white)+C(26,24,2)+P('M37 15 49 35 42 34 52 50')],
 ['牛魔王',P('M8 7Q4 34 30 37Q60 34 56 7Q45 36 8 7',gold)+C(32,39,15,ink)+C(32,49,8,gold)],
 ['铁扇公主',P('M26 45Q-1 23 51 6Q61 44 26 45Z',jade)+P('M15 57 45 15M29 39l1-13m6 4 10-3')],
 ['红孩儿',flame],
 ['哪吒',C(32,32,24,red)+C(32,32,17,gold)+C(32,32,11,white)+P('M10 16Q22 9 36 36T59 39',red)],
 ['二郎神',P('M6 32Q32 2 58 32Q32 62 6 32Z',white)+C(32,32,11,gold)+C(32,32,5)],
 ['嫦娥',moon+P('M40 10Q11 39 52 42Q25 67 11 38Q5 12 40 10',white)],
 ['后羿',C(45,19,13,red)+bow],
 ['女娲',[red,sky,gold,jade,white].map((c,i)=>C(32+17*Math.sin(i*1.257),32+17*Math.cos(i*1.257),10,c)).join('')],
 ['盘古',P('M13 53 44 8 50 12 19 57Z',gold)+P('M17 10 51 30 43 43Q16 38 17 10Z',sky)],
 ['夸父',C(43,18,13,gold)+P('M9 50 26 30 29 51M6 32l14-12 10 4M34 41l18-4')],
 ['雷公',P('M31 5 10 37h19l-5 23 30-36H36L46 5Z',gold)],
 ['诸葛亮',fan],
 ['关羽',P('M9 56 42 12')+P('M28 23 44 7Q63 19 42 44Q45 29 28 23Z',jade)],
 ['张飞',P('M16 58 33 29')+P('M28 37Q19 24 42 17L50 5Q60 24 41 29L32 41Z',ink)],
 ['刘备',blade+'<g transform="translate(64 0) scale(-1 1)">'+blade+'</g>'],
 ['赵云',P('M8 55 42 20')+P('M35 23 55 7 48 27Z',white)+P('M38 25Q45 41 31 46L27 35Z',red)],
 ['曹操',book+P('M6 52 52 12')+P('M43 16 58 5 53 20Z',ink)],
 ['武松',P('M17 15 47 15 42 26Q67 52 32 57Q-3 52 22 26Z',gold)+R(18,9,28,9,red)+P('M20 40h24m-12-10v20')],
 ['林黛玉',P('M7 54 51 9M33 27l13 2 8 9')+C(19,20,7,'#ffaabe')+C(38,46,6,'#ffaabe')],
 ['贾宝玉',P('M18 6Q22 35 45 6')+C(32,35,18,jade)+C(32,35,7,white)+P('M32 53v7')],
 ['花木兰',blade+C(17,19,8,red)+C(17,19,3,gold)],
 ['白雪公主',P('M32 21Q5 6 11 38Q18 59 32 52Q48 61 54 33Q55 9 32 21Z',red)+P('M32 21 28 7M32 17Q39 2 51 11Z',jade)],
 ['灰姑娘',P('M8 43Q27 41 47 17L55 26 50 52H45V39L30 50H10Z',sky)+P('M17 26v10m-5-5h10')],
 ['小红帽',P('M9 50Q4 4 32 6Q60 4 55 50L36 43 28 43Z',red)+C(32,31,14,white)+C(32,48,6,red)],
 ['匹诺曹',hat+P('M20 48h17l22 4-36 4Z',gold)],
 ['福尔摩斯',C(25,25,18,sky)+C(25,25,13,white)+P('M36 40 51 56 57 50 41 35Z',gold)],
 ['罗宾汉',bow+P('M8 23 31 4 44 25Z',jade)],
 ['爱丽丝',C(32,32,24,white)+P('M32 15v17l12 7M32 8V3m-6 0h12')+C(32,32,3,gold)],
 ['白兔先生',P('M17 33Q2-15 27 12L32 31Q48-14 51 12L45 37',white)+C(32,40,17,white)+P('M32 29v11l-7 4')],
 ['红心王后',crown+P('M32 53Q5 35 21 27Q28 24 32 31Q41 19 48 31Q53 38 32 53Z',red)],
 ['疯帽匠',P('M16 47 10 9Q32 2 54 9L48 47Z',jade)+R(5,45,54,9,ink)+R(15,34,34,10,gold)+R(33,15,12,21,white)],
 ['小美人鱼',P('M18 6Q54 7 35 40Q55 32 57 46Q43 56 32 44Q27 62 10 53Q12 39 28 39Q36 19 18 6Z',jade)+P('M30 20q4 7 10 0M32 28q4 6 8 0')],
 ['睡美人',P('M10 49 49 12M14 37l13 13')+C(31,28,13,gold)+C(31,28,6,white)+P('M41 15Q55 12 51 31T58 52',red)],
 ['拇指姑娘',P('M32 57V35M32 52Q8 51 9 39Q27 37 32 52Z',jade)+P('M32 42Q8 40 9 13L23 23 32 5 41 23 55 13Q56 40 32 42Z',red)],
 ['丑小鸭',P('M5 33Q29 45 33 28A12 12 0 1 1 50 31Q52 56 25 53Q9 52 5 33Z',gold)+C(45,19,2)+P('M53 20l8 4-9 3',red)+P('M17 39q10 10 19-2')],
 ['青蛙王子',C(32,38,19,jade)+C(19,26,8,white)+C(45,26,8,white)+C(20,26,3)+C(44,26,3)+P('M23 42q9 9 18 0M24 18 21 6l8 5 3-8 5 8 7-5-4 12Z',gold)],
 ['长发公主',P('M22 7Q50 4 40 24T38 44Q56 56 20 60Q39 51 23 42T21 23Z',gold)+P('M21 15l21 12M18 28l22 13M24 43l14 10')+C(34,48,5,red)],
 ['小飞侠',P('M6 44 22 11Q46 12 58 43Z',jade)+P('M5 44 19 33 57 38 53 49Z',jade)+P('M29 35Q31 9 56 5Q56 23 29 35Z',red)],
 ['铁钩船长',R(24,6,16,14,gold)+P('M28 20H36V40Q48 54 52 31L45 32 54 20Q67 55 37 57Q18 54 28 20Z',sky)],
 ['阿拉丁',P('M8 30Q7 15 21 26L23 36 45 32 57 21Q53 46 30 47V53H17L22 46Q6 44 8 30Z',gold)+P('M45 17Q59 12 40 6M17 29h25')+C(30,24,4,red)],
 ['阿里巴巴',P('M5 53V31Q29-16 59 31V53Z',gold)+P('M19 53V34Q31 12 45 34V53Z',ink)+C(31,44,6,gold)],
 ['辛巴达',P('M4 40H60L48 54H17Z',red)+P('M31 40V5L8 34H31M36 12 55 35H36Z',white)+P('M9 58q10-5 22 0t22 0')],
 ['火柴女孩',P('M15 54 39 16M26 56 49 30M5 44 18 18')+C(18,18,5,red)+C(49,30,5,red)+P('M40 23Q25 20 40 3Q53 20 40 23Z',gold)],
 ['姜子牙',P('M6 54Q15 10 46 9L51 49M51 49v10')+P('M9 54q7-5 14 0t14 0')+C(50,38,4,red)],
 ['妲己',P('M30 51Q-2 43 8 13Q27 24 30 51M34 51Q66 43 56 13Q37 24 34 51M32 53Q10 22 32 4Q54 22 32 53Z',red)+P('M23 17 32 5 41 17 32 23Z',white)],
 ['李靖',P('M32 4 12 21H52ZM19 22V50H45V22M8 52H56M10 39H54L32 25Z',gold)+P('M28 51V43H36V51',red)],
 ['玉皇大帝',R(6,10,52,10,gold)+R(16,20,32,23,ink)+[11,21,31,41,51].map(x=>P('M'+x+' 20v29')+C(x,50,3,jade)).join('')],
 ['太上老君',R(22,7,20,9,gold)+P('M26 16Q9 20 21 31Q1 54 32 58Q63 54 43 31Q55 20 38 16Z',gold)+R(20,29,24,5,red)],
 ['观音菩萨',P('M25 25H39Q33 34 45 40Q52 55 32 56Q12 55 19 40Q31 34 25 25Z',white)+P('M32 25Q33 4 55 8Q45 20 36 16M32 23Q12 23 9 9Q27 7 32 23Z',jade)],
 ['东海龙王',crown+P('M3 40q7-8 15 0t15 0t15 0t13 0v14H3Z',sky)],
 ['白骨精',P('M8 56 56 35M8 35 56 56')+P('M22 41V35A17 17 0 1 1 42 35V41Z',white)+C(25,24,4)+C(39,24,4)+P('M29 36v5m6-5v5')],
 ['神农',P('M32 55V18Q32 2 52 9Q50 20 32 18Z',jade)+P('M32 54Q5 54 19 36Q10 17 32 19Q54 17 45 36Q59 54 32 54Z',jade)+P('M20 36H44')],
 ['七仙女',P('M7 20Q25 7 33 25T57 17L56 38Q38 57 28 38T7 43Z',red)+C(31,30,6,gold)],
 ['牛郎',P('M7 14Q17 32 29 20H35Q47 32 57 14Q56 35 45 33L40 52H24L19 33Q8 35 7 14Z',gold)+C(26,36,2)+C(38,36,2)+R(23,43,18,10,white)],
 ['织女',R(15,10,34,44,red)+R(9,7,46,8,gold)+R(9,49,46,8,gold)+P('M16 19l32 12-32 13 32-3M48 41Q59 40 56 55')],
 ['白素贞',P('M23 8Q44 3 41 18Q39 26 24 29Q8 42 39 40Q65 51 30 57H9Q49 49 26 49Q-9 41 20 21L29 17Z',white)+C(27,12,2)],
 ['许仙',P('M4 32Q32-12 60 32Z',red)+P('M18 32Q29 2 46 32M32 8V50Q23 62 19 49')],
 ['鲁智深',P('M32 56V39M32 44Q6 39 9 12Q28 12 32 44M32 41Q54 34 51 8Q28 13 32 41Z',jade)+P('M5 55Q32 47 59 55')],
 ['沉香',P('M4 55 19 27 31 55 44 28 60 55Z',jade)+P('M19 39 47 5M29 10 51 25 41 33 21 14Z',gold)]
 ]
 return cards.map(([name,art])=>[picture(art,'#e7eaff'),name])
}
