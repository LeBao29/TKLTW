from django.contrib import messages
from django.core.mail import send_mail
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.validators import validate_email
from django.db import transaction, IntegrityError
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods
from apps.accounts.models import User, UserRole, UserStatus
from apps.accounts.permissions import role_required
from .models import CompanyProfile, CompanyStaffGrant, CompanyStaffRole, ReviewStatus

STAFF_ROLES = [(code, label) for code, label in CompanyStaffRole.choices if code != CompanyStaffRole.OWNER]


@role_required(UserRole.EMPLOYER)
@require_http_methods(["GET", "POST"])
def manage_staff(request):
    company = get_object_or_404(CompanyProfile, user=request.user)
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "invite":
            email = request.POST.get("email", "").strip().lower()
            roles = set(request.POST.getlist("roles"))
            try:
                validate_email(email)
                if not roles or not roles <= {code for code, _ in STAFF_ROLES}:
                    raise ValidationError("Chọn vai trò hợp lệ.")
                with transaction.atomic():
                    locked = CompanyProfile.objects.select_for_update().get(pk=company.pk)
                    if locked.status != ReviewStatus.VERIFIED:
                        raise ValidationError("Doanh nghiệp cần được xác minh.")
                    user = User.objects.create_user(email=email, password=None, role=UserRole.EMPLOYER, status=UserStatus.ACTIVE, verified_at=timezone.now())
                    CompanyStaffGrant.objects.bulk_create([CompanyStaffGrant(company=locked, user=user, role=role, active=True) for role in roles])
            except (ValidationError, IntegrityError):
                messages.error(request, "Không thể tạo tài khoản. Kiểm tra email, vai trò và trạng thái xác minh.")
            else:
                url = request.build_absolute_uri(reverse("accounts:forgot-password"))
                try:
                    sent = send_mail("Lời mời tham gia InternDN", f"Bạn được mời vào {company.name}. Đặt mật khẩu qua OTP tại {url}", None, [email])
                except Exception:
                    sent = 0
                messages.success(request, "Đã tạo tài khoản nhân viên.")
                if not sent:
                    messages.warning(request, "Chưa gửi được email. Nhân viên có thể dùng chức năng quên mật khẩu.")
        elif action in ("revoke", "restore"):
            from django.http import Http404
            raw = request.POST.get("grant", "")
            if not raw.isascii() or not raw.isdigit() or len(raw) > 18:
                raise Http404
            grant = get_object_or_404(CompanyStaffGrant, pk=request.POST.get("grant"), company=company)
            if grant.role == CompanyStaffRole.OWNER:
                raise PermissionDenied
            grant.active = action == "restore"
            grant.save(update_fields=["active", "updated_at"])
        else:
            raise PermissionDenied
        return redirect("companies:staff-manage")
    return render(request, "companies/staff_manage.html", {"company": company, "roles": STAFF_ROLES, "grants": company.staff_grants.select_related("user").order_by("user__email", "role")})


@role_required(UserRole.EMPLOYER)
@require_http_methods(["GET", "POST"])
def staff_home(request):
    from .workflow import workspace, perform
    if request.method == "POST":
        try:
            perform(request.user, request.POST)
        except ValidationError as exc:
            messages.error(request, " ".join(exc.messages))
        else:
            messages.success(request, "Đã cập nhật hồ sơ.")
        from urllib.parse import urlencode
        params = urlencode({k: request.POST.get(k, "") for k in ("company", "role")})
        return redirect(reverse("companies:staff-home") + "?" + params)
    return render(request, "companies/staff_home.html", workspace(request.user, request.GET))
