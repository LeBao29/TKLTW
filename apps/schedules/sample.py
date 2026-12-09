"""Downloadable Excel template for the weekly timetable importer."""
from io import BytesIO
from datetime import time
from django.http import FileResponse
from django.views.decorators.http import require_GET
from apps.accounts.permissions import role_required
from .weekly_importers import FIELDS

EXAMPLE_ROWS = (
    ("Lập trình Web", 0, "07:00", "09:00"),
    ("Cơ sở dữ liệu", 1, "09:00", "11:00"),
    ("Mạng máy tính", 3, "13:00", "15:00"),
)

def build_sample():
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.worksheet.datavalidation import DataValidation
    wb = Workbook()
    ws = wb.active
    ws.title = "Thoi khoa bieu"
    ws.append(FIELDS)
    for subject, weekday, start, end in EXAMPLE_ROWS:
        ws.append((subject, weekday, time.fromisoformat(start), time.fromisoformat(end)))
    for cell in ws[1]:
        cell.fill = PatternFill("solid", fgColor="047857")
        cell.font = Font(color="FFFFFF", bold=True)
        cell.alignment = Alignment(vertical="center")
    ws.row_dimensions[1].height = 25
    for col, width in zip("ABCD", (34, 14, 18, 18)):
        ws.column_dimensions[col].width = width
    for row in ws.iter_rows(min_row=2, min_col=3, max_col=4):
        for cell in row:
            cell.number_format = "hh:mm"
    ws.freeze_panes = "A2"
    days = DataValidation(type="whole", operator="between", formula1="0", formula2="6", allow_blank=True)
    days.showErrorMessage = True
    days.error = "Nhập số từ 0 đến 6."
    ws.add_data_validation(days)
    days.add("B2:B501")
    guide = wb.create_sheet("Huong dan")
    for row in (
        ("HƯỚNG DẪN NHẬP THỜI KHÓA BIỂU",),
        ("Thay ba dòng ví dụ bằng lịch học thật của bạn.",),
        ("Giữ nguyên tên bốn cột tại dòng đầu tiên của sheet Thoi khoa bieu.",),
        ("subject: tên môn học; không cần mã học phần hay phòng học.",),
        ("weekday: 0 = Thứ 2, 1 = Thứ 3, 2 = Thứ 4, 3 = Thứ 5, 4 = Thứ 6, 5 = Thứ 7, 6 = Chủ nhật.",),
        ("start_time, end_time: giờ 24h, ví dụ 07:00 và 09:00.",),
        ("Giờ kết thúc phải sau giờ bắt đầu, cùng ngày.",),
        ("Mỗi dòng là một buổi học lặp lại hằng tuần. Không cần ngày hiệu lực.",),
        ("Tối đa 500 dòng dữ liệu và file 2 MB. Lưu định dạng .xlsx.",),
        ("Tải file lên, xem trước, rồi xác nhận thêm hoặc thay thế lịch học.",),
    ):
        guide.append(row)
    guide.column_dimensions["A"].width = 105
    guide["A1"].font = Font(bold=True, color="047857", size=14)
    wb.active = 0
    buf = BytesIO()
    wb.save(buf)
    wb.close()
    buf.seek(0)
    return buf

@role_required("STUDENT")
@require_GET
def download_sample(request):
    return FileResponse(build_sample(), as_attachment=True,
                        filename="InternDN_ThoiKhoaBieu_Mau.xlsx",
                        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
