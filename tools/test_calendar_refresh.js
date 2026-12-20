// Exercise the real notification poll with a minimal DOM/fetch stub.
const assert = require("node:assert/strict");
const vm = require("node:vm");
const fs = require("node:fs");
const bell = {dataset:{notificationStatus:"/notifications/unread-count/"}, querySelector(){return null;},
    classList:{toggle(){}}, setAttribute(){}, hasAttribute(){return false;}};
let open=false, calendarFetches=0, replacements=0, now=100000, tick;
const fragment={dataset:{interviewCalendarFragment:"week"},querySelector(){return open?{}:null;},replaceWith(){replacements++;}};
const document={hidden:false,querySelector(){return bell;},querySelectorAll(){return [fragment];},addEventListener(){}};
const fetch=async url=>url===bell.dataset.notificationStatus
    ? {ok:true,json:async()=>({unread_count:0,latest_unread:null})}
    : (calendarFetches++,{ok:true,text:async()=>""});
class DOMParser {parseFromString(){return {querySelector:()=>({})};}}
vm.runInNewContext(fs.readFileSync("static/js/notification-bell.js","utf8"),{
    document,fetch,DOMParser,location:{href:"/interviews/calendar/"},Date:{now:()=>now},
    setInterval(fn){tick=fn;}
});
(async()=>{
    await new Promise(setImmediate);
    assert.equal(calendarFetches,1);
    assert.equal(replacements,1);
    // An expanded decision form must survive the next periodic refresh.
    now+=30001;open=true;await tick();
    assert.equal(calendarFetches,1);
    assert.equal(replacements,1);
    open=false;await tick();
    assert.equal(calendarFetches,2);
    assert.equal(replacements,2);
    now+=10000;await tick();
    assert.equal(calendarFetches,2);
    console.log("Calendar refresh PASS");
})().catch(error=>{console.error(error);process.exitCode=1;});
