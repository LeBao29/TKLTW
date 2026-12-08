from datetime import date,datetime,time,timedelta
from io import BytesIO
from zipfile import ZipFile
from zoneinfo import ZoneInfo

FIELDS=("subject","weekday","start_time","end_time","valid_from","valid_to")
def dayvalue(v):
    if isinstance(v,datetime): return v.date()
    if isinstance(v,date): return v
    return date.fromisoformat(str(v))
def minute(v):
    if isinstance(v,datetime): v=v.time()
    if isinstance(v,time): return v.hour*60+v.minute
    if str(v)=="24:00": return 1440
    t=time.fromisoformat(str(v)); return t.hour*60+t.minute
def row(values):
    subject,weekday,start,end,first,last=values
    weekday=int(weekday)
    a,b=minute(start),minute(end)
    first,last=dayvalue(first),dayvalue(last)
    if not 0<=weekday<=6 or not 0<=a<b<=1440 or first>last or not subject or len(str(subject))>150:
        raise ValueError("Dữ liệu lịch không hợp lệ")
    return dict(subject=str(subject),kind="STUDY",weekday=weekday,start_time=a,end_time=b,valid_from=first.isoformat(),valid_to=last.isoformat())
def parse_upload(upload,first,last):
    if last<first or (last-first).days>366: raise ValueError("Khoảng import tối đa 367 ngày")
    data=upload.read(2_000_001)
    if len(data)>2_000_000: raise ValueError("File vượt quá 2 MB")
    rows=[];errors=[]
    if upload.name.lower().endswith(".xlsx"):
        from openpyxl import load_workbook
        with ZipFile(BytesIO(data)) as z:
            if sum(i.file_size for i in z.infolist())>20_000_000: raise ValueError("Excel giải nén quá lớn")
        wb=load_workbook(BytesIO(data),read_only=True,data_only=True)
        try:
            it=wb.active.iter_rows(values_only=True)
            if tuple(next(it,()))!=FIELDS: raise ValueError("Header bắt buộc: "+", ".join(FIELDS))
            for i,values in enumerate(it,2):
                if i>501: raise ValueError("Tối đa 500 dòng")
                if not any(v is not None for v in values): continue
                try: rows.append(row(values))
                except (ValueError,TypeError,OverflowError) as e: errors.append(f"Dòng {i}: {e}")
        finally: wb.close()
    elif upload.name.lower().endswith(".ics"):
        from icalendar import Calendar
        zone=ZoneInfo("Asia/Ho_Chi_Minh")
        cal=Calendar.from_ical(data)
        for i,event in enumerate(cal.walk("VEVENT"),1):
            try:
                if any(k in event for k in ("RRULE","RDATE","EXDATE","RECURRENCE-ID")):
                    raise ValueError("Lịch lặp/ngoại lệ chưa được hỗ trợ; hãy xuất các buổi riêng lẻ")
                a,b=event.decoded("DTSTART"),event.decoded("DTEND")
                if not isinstance(a,datetime) or not isinstance(b,datetime): raise ValueError("Không hỗ trợ sự kiện cả ngày")
                a=a.astimezone(zone) if a.tzinfo else a.replace(tzinfo=zone)
                b=b.astimezone(zone) if b.tzinfo else b.replace(tzinfo=zone)
                if not first<=a.date()<=last: continue
                if a.date()!=b.date(): raise ValueError("Sự kiện qua đêm chưa hỗ trợ")
                rows.append(row([str(event.get("SUMMARY","Buổi học")),a.weekday(),a.time(),b.time(),a.date(),a.date()]))
            except (ValueError,TypeError,KeyError) as e: errors.append(f"Sự kiện {i}: {e}")
    else: raise ValueError("Chỉ hỗ trợ .xlsx hoặc .ics")
    unique=[]
    for r in rows:
        if r in unique: errors.append("Trùng trong file: "+r["subject"])
        else: unique.append(r)
    return unique,errors
