const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");
const source = fs.readFileSync(path.join(__dirname, "../apps/messaging/static/messaging/conversation.js"), "utf8");
function element() {
    return {handlers:{}, addEventListener(name, fn) { this.handlers[name] = fn; }};
}
(async () => {
    const detail = {open: true};
    const box = Object.assign(element(), {dataset:{updates:"/updates/", user:"1"},
        innerHTML:"original", scrollHeight:100, clientHeight:50, scrollTop:50,
        querySelector: () => detail.open ? detail : null});
    const read = element(), status = element(), refresh = element(), count = element();
    const requestURLs = [];
    const responses = [
        {status:200, ok:true, json:async()=>({html:"changed", version:"v2", unread:1})},
        {status:400, json:async()=>({error:"Invalid"})},
        {status:204},
        {status:200, ok:true, json:async()=>({html:"recalled", version:"v3", unread:0})},
    ];
    const document = Object.assign(element(), {hidden:false, getElementById: id => ({
        "conversation-box":box, "chat-read":read, "chat-status":status, "chat-refresh":refresh, "chat-count":count
    })[id]});
    const fetch = async (url, options) => {requestURLs.push({url:String(url), options}); return responses.shift();};
    const window = Object.assign(element(), {fetch});
    vm.runInNewContext(source, {document,window,fetch,URL,location:{href:"https://example.test/chat/"},
        AbortController,FormData:class {constructor(form){this.form=form;}}, setTimeout:()=>1,clearTimeout:()=>{}});
    await new Promise(setImmediate);
    assert.equal(box.innerHTML,"original", "open editor must not be overwritten by polling");
    assert.equal(count.textContent,1);
    assert.match(status.textContent,/Đóng mục/);
    const button = {disabled:false}, error = {hidden:true};
    const form = {action:"/recall/", matches:()=>true, querySelector:s=>s.includes("button")?button:error,
        closest:()=>detail};
    const event = {target:form, preventDefault(){this.prevented=true;}};
    await box.handlers.submit(event);
    assert.equal(event.prevented,true);
    assert.equal(error.textContent,"Invalid");
    assert.equal(detail.open,true);
    assert.equal(button.disabled,false);
    await box.handlers.submit(event);
    await new Promise(setImmediate);
    assert.equal(detail.open,false);
    assert.equal(box.innerHTML,"recalled");
    assert.equal(count.textContent,0);
    assert.equal(requestURLs[2].options.headers["X-Chat-Request"],"mutate");
    assert.equal(new URL(requestURLs[3].url).searchParams.get("version"),"");
    console.log("Chat mutations: all assertions passed");
})().catch(error=>{console.error(error);process.exitCode=1;});
