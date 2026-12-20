(() => {
  "use strict";
  const minute = value => {
    if (!/^\d{1,2}:\d{2}$/.test(value.trim())) return null;
    const [h,m] = value.trim().split(":").map(Number);
    return (h<24 && m<60) || (h===24 && m===0) ? h*60+m : null;
  };
  const union = ranges => {
    let total=0, end=0;
    for (const [a,b] of ranges.sort((x,y)=>x[0]-y[0])) {
      total+=Math.max(0,b-Math.max(a,end)); end=Math.max(end,b);
    }
    return total;
  };
  const format = n => (Math.floor(n/60)+" giờ "+(n%60)+" phút");
  const selectedTime = (hour, min) => hour && min ? minute(hour+":"+min) : null;
  function calculate() {
    const days=Array.from({length:7},()=>[]);
    for (const row of form.querySelectorAll('[data-formset="shifts"] [data-rows] [data-row]')) {
      const field=k=>row.querySelector('[name$="-'+k+'"]');
      if(field("DELETE").checked || field("weekday").value==="") continue;
      const time=k=>selectedTime(field(k+"_0").value,field(k+"_1").value);
      const d=Number(field("weekday").value), a=time("start_time"), b=time("end_time");
      if(a!==null && b!==null && a<b && d>=0 && d<7) days[d].push([a,b]);
    }
    const first=form.querySelector('[name="start_date"]').value, last=form.querySelector('[name="end_date"]').value;
    const result=totals(days,first,last);
    document.getElementById("weekly-hours").textContent=format(result.weekly);
    document.getElementById("period-hours").textContent=result.known?format(result.total):"Chọn kỳ học việc hợp lệ";
  }
  function totals(days,first,last) {
    const mins=days.map(union);
    const a=Date.parse(first+"T00:00:00Z"), b=Date.parse(last+"T00:00:00Z");
    const known=Number.isFinite(a)&&Number.isFinite(b)&&b>=a&&b-a<=366*86400000;
    let total=0; const active=new Set();
    if(known) for(let t=a;t<=b;t+=86400000) { const day=(new Date(t).getUTCDay()+6)%7; total+=mins[day]; active.add(day); }
    return {known,total,weekly:mins.reduce((s,m,i)=>s+(!known||active.has(i)?m:0),0)};
  }
  if(typeof module==="object" && module.exports) { module.exports={minute,union,totals,selectedTime}; return; }
  const form=document.getElementById("opportunity-composer");
  if(!form)return;
  for(const section of form.querySelectorAll("[data-formset]")) {
    section.querySelector("[data-add]").addEventListener("click",()=>{
      const count=section.querySelector('[name$="-TOTAL_FORMS"]'), n=Number(count.value);
      if(n>=100)return;
      section.querySelector("[data-rows]").insertAdjacentHTML("beforeend",section.querySelector("[data-empty]").innerHTML.replaceAll("__prefix__",String(n)));
      count.value=n+1;
      calculate();
    });
  }
  form.addEventListener("input",calculate);
  form.addEventListener("change",calculate);
  form.addEventListener("submit", event => {
    const status = document.getElementById("composer-status");
    if (status) status.textContent = event.submitter?.value === "draft" ? "Đang lưu bản nháp…" : "Đang gửi tin…";
  });
  const errors = document.getElementById("composer-errors");
  if (errors) errors.focus();
  calculate();
})();
