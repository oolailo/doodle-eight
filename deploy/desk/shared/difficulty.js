function splitMix(x){
 const stops=[[100,0],[50,0],[20,20],[0,50],[0,100]],i=Math.min(3,Math.floor(x/25))
 const [e,h]=stops[i].map((v,j)=>Math.round(v+(stops[i+1][j]-v)*(x-i*25)/25))
 return [e,100-e-h,h]
}
function mixText(x){
 const [e,m,h]=splitMix(x)
 return '简单 '+e+'%　普通 '+m+'%　困难 '+h+'%'
}
