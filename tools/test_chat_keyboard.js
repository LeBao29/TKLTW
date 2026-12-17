const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");
function element() {
    return {handlers: {}, addEventListener(type, fn) { this.handlers[type] = fn; }};
}
const body = Object.assign(element(), {value: ""});
const file = Object.assign(element(), {files: []});
const form = element(), clear = element(), win = element();
const elems = {"chat-compose":form, id_body:body, id_attachment:file, "chat-clear-file":clear};
let sent = 0;
form.requestSubmit = () => {
    const e = {preventDefault(){this.cancelled=true;}};
    form.handlers.submit(e);
    if (!e.cancelled) sent++;
};
vm.runInNewContext(fs.readFileSync(path.join(__dirname, "../apps/messaging/static/messaging/conversation.js"), "utf8"),
    {document:{getElementById:id => elems[id]}, window:win});
function key(props={}) {
    const e = {key:"Enter", preventDefault(){this.cancelled=true;}, ...props};
    body.handlers.keydown(e);
    return !!e.cancelled;
}
assert.equal(key(), true); assert.equal(sent, 0);
body.value="Xin chào";
assert.equal(key({shiftKey:true}), false); assert.equal(sent, 0);
body.handlers.compositionstart();
assert.equal(key(), false); assert.equal(sent, 0);
body.handlers.compositionend();
assert.equal(key({isComposing:true}), false);
assert.equal(key({keyCode:229}), false);
assert.equal(key(), true); assert.equal(sent, 1);
key(); assert.equal(sent, 1);
win.handlers.pageshow();
body.value=""; file.files=[{}]; file.handlers.change();
assert.equal(clear.hidden, false);
key(); assert.equal(sent, 2);
win.handlers.pageshow();
file.files=[]; file.handlers.change();
assert.equal(clear.hidden, true);
key(); assert.equal(sent, 2);
console.log("Chat keyboard: all assertions passed");
