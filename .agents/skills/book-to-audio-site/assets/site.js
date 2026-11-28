(function(){
var audios={},list=[];
Array.prototype.forEach.call(document.querySelectorAll('audio[data-section]'),function(a){audios[a.getAttribute('data-section')]=a;list.push(a)});
var btn=document.getElementById('global-stop'),locateBtn=document.getElementById('global-locate'),playingSection=null,lastAudio=null,lastTarget=null;
function updateBtn(){var playing=list.filter(function(a){return !a.paused}),any=playing.length>0;if(any){lastAudio=playing[0]}playingSection=any?playing[0].getAttribute('data-section'):null;btn.setAttribute('data-state',any?'playing':'paused');btn.setAttribute('aria-label',any?'暫停':'繼續播放');btn.title=any?'暫停':'繼續播放';updateLocate()}
document.addEventListener('play',function(e){if(e.target&&e.target.tagName==='AUDIO'){list.forEach(function(a){if(a!==e.target){a.pause()}})}},true);
list.forEach(function(a){a.addEventListener('play',updateBtn);a.addEventListener('pause',updateBtn);a.addEventListener('ended',function(){var next=list[list.indexOf(a)+1];if(next){lastAudio=next;next.currentTime=0;next.play().catch(function(){})}updateBtn()})});
btn.addEventListener('click',function(){var playing=list.filter(function(a){return !a.paused});if(playing.length){playing.forEach(function(a){a.pause()})}else if(lastAudio){lastAudio.play().catch(function(){})}});
function seek(a,t){
  var go=function(){if(a.seekable.length&&a.seekable.end(a.seekable.length-1)>=t){a.currentTime=t;a.play();return}var p=a.play();if(p&&p.catch){p.catch(function(){})}setTimeout(go,150)};
  if(a.readyState>=1){go()}else{a.addEventListener('loadedmetadata',go,{once:true});a.load()}}
var targets=Array.prototype.slice.call(document.querySelectorAll('[data-start][data-audio]'));
var nav=document.querySelector('.nav');
if(nav){var syncNav=function(){document.documentElement.style.setProperty('--nav-h',nav.offsetHeight+'px')};if(window.ResizeObserver){new ResizeObserver(syncNav).observe(nav)}window.addEventListener('resize',syncNav);syncNav()}
var lastUserScroll=0;
['wheel','touchstart'].forEach(function(ev){document.addEventListener(ev,function(){lastUserScroll=Date.now()},{passive:true})});
function reveal(el,force){if(!el||(!force&&Date.now()-lastUserScroll<2000)){return}var r=el.getBoundingClientRect(),top=Math.max(80,innerHeight*0.18),bottom=innerHeight*0.82;if(force||r.top<top||r.bottom>bottom){el.scrollIntoView({behavior:(document.hidden||matchMedia('(prefers-reduced-motion: reduce)').matches)?'auto':'smooth',block:'center'})}}
function updateLocate(){var el=playingSection==='lesson'?current:item;if(!playingSection||!el){locateBtn.style.display='none';return}var r=el.getBoundingClientRect(),top=(nav?nav.getBoundingClientRect().bottom:0)+8,bottom=innerHeight-88;locateBtn.style.display=(r.bottom>top&&r.top<bottom)?'none':'flex'}
window.addEventListener('scroll',updateLocate,{passive:true});window.addEventListener('resize',updateLocate);
targets.forEach(function(el){var a=audios[el.getAttribute('data-audio')],t=parseFloat(el.getAttribute('data-start'));if(!a||isNaN(t)){return}
  el.classList.add('playable');
  el.addEventListener('click',function(){lastTarget=el;lastAudio=a;seek(a,t)});
  el.addEventListener('keydown',function(e){if(e.key==='Enter'){e.preventDefault();lastTarget=el;lastAudio=a;seek(a,t)}else if(e.key===' '){e.preventDefault();el._spaceDown=true}});
  el.addEventListener('keyup',function(e){if(e.key===' '){e.preventDefault();if(!el._spaceDown){return}el._spaceDown=false;if(!a.paused){a.pause()}else if(lastTarget===el&&lastAudio===a&&a.currentTime>0){a.play().catch(function(){})}else{lastTarget=el;lastAudio=a;seek(a,t)}}});
});
var lesson=audios.lesson;
if(lesson){
  var blocks=targets.filter(function(el){return el.getAttribute('data-audio')==='lesson'}),current=null;
  function highlight(){var t=lesson.currentTime,act=null;if(!lesson.paused&&!lesson.ended){for(var i=blocks.length-1;i>=0;i--){if(t>=parseFloat(blocks[i].getAttribute('data-start'))-0.05){act=blocks[i];break}}}
    if(act!==current&&(act||lesson.ended)){if(current){current.classList.remove('active')}current=act;if(current){current.classList.add('active');reveal(current)}updateLocate()}}
  lesson.addEventListener('timeupdate',highlight);lesson.addEventListener('seeked',highlight);lesson.addEventListener('pause',highlight);lesson.addEventListener('ended',highlight);
}
var items=targets.filter(function(el){return el.tagName!=='ARTICLE'}),item=null;
function highlightItem(){var act=null,tt=-Infinity;list.forEach(function(a){if(!a.paused){var t=a.currentTime;items.forEach(function(el){var s=parseFloat(el.getAttribute('data-start'));if(el.getAttribute('data-audio')===a.getAttribute('data-section')&&t>=s-0.05&&s>tt){act=el;tt=s}})}});
  if(act&&act!==item){if(item){item.classList.remove('active')}item=act;item.classList.add('active');reveal(item);updateLocate()}}
list.forEach(function(a){a.addEventListener('timeupdate',highlightItem);a.addEventListener('seeked',highlightItem);a.addEventListener('pause',highlightItem);a.addEventListener('ended',highlightItem)});
locateBtn.addEventListener('click',function(){var el=playingSection==='lesson'?current:item;if(el){reveal(el,true)}else if(playingSection){var sec=document.getElementById(playingSection);if(sec){sec.scrollIntoView({behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth',block:'start'})}}});
updateBtn()})();