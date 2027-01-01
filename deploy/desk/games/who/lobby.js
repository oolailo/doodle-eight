const roomGame='who'
function exitGameView(){
 stopVoice();session=null;$('voicebar').hidden=true
 $('finish').hidden=true
}
function roomPayload(data){
 if(current?.phase==='play'&&data.known===current.deal&&current.flipRev){
  data={...data,flipRev:current.flipRev,flips:current.flips}
 }
 return data
}
