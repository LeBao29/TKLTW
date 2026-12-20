from django.contrib import messages
from django.core.mail import send_mail
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.validators import validate_email
from django.db import transaction, IntegrityError
from django.http import Http404
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods
from apps.accounts.audit import log_event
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
        elif action == "set-roles":
            from .workflow import number
            roles = set(request.POST.getlist("roles"))
            allowed = {code for code, _ in STAFF_ROLES}
            if not roles <= allowed:
                raise PermissionDenied
            with transaction.atomic():
                locked = CompanyProfile.objects.select_for_update().get(pk=company.pk)
                if locked.status != ReviewStatus.VERIFIED:
                    messages.error(request, "Doanh nghiệp cần được xác minh.")
                    return redirect("companies:staff-manage")
                staff_id = number(request.POST.get("staff"))
                grants = list(locked.staff_grants.select_for_update().filter(
                    user_id=staff_id, user__role=UserRole.EMPLOYER, role__in=allowed))
                if not grants or staff_id == request.user.pk:
                    raise Http404
                by_role = {grant.role: grant for grant in grants}
                before = sorted(grant.role for grant in grants if grant.active)
                for code in allowed:
                    grant = by_role.get(code)
                    enabled = code in roles
                    if grant and grant.active != enabled:
                        grant.active = enabled
                        grant.save(update_fields=["active", "updated_at"])
                    elif not grant and enabled:
                        CompanyStaffGrant.objects.create(
                            company=locked, user_id=staff_id, role=code, active=True)
                log_event("company_staff_roles_updated", actor=request.user, target=grants[0].user,
                          request=request, company_id=company.pk, previous_roles=before, roles=sorted(roles))
            messages.success(request, "Đã cập nhật vai trò nhân viên.")
        elif action in ("revoke", "restore"):
            raw = request.POST.get("grant", "")
            if not raw.isascii() or not raw.isdigit() or len(raw) > 18:
                raise Http404
            with transaction.atomic():
                locked = CompanyProfile.objects.select_for_update().get(pk=company.pk)
                grant = get_object_or_404(locked.staff_grants.select_for_update(), pk=raw)
                if grant.role == CompanyStaffRole.OWNER:
                    raise PermissionDenied
                if action == "restore" and locked.status != ReviewStatus.VERIFIED:
                    messages.error(request, "Doanh nghiệp cần được xác minh.")
                    return redirect("companies:staff-manage")
                grant.active = action == "restore"
                grant.save(update_fields=["active", "updated_at"])
        else:
            raise PermissionDenied
        return redirect("companies:staff-manage")
    grants = list(company.staff_grants.exclude(role=CompanyStaffRole.OWNER).select_related("user").order_by("user__email", "role"))
    staff = {}
    for grant in grants:
        row = staff.setdefault(grant.user_id, {"user": grant.user, "active_roles": set()})
        if grant.active:
            row["active_roles"].add(grant.role)
    return render(request, "companies/staff_manage.html", {
        "company": company, "roles": STAFF_ROLES, "grants": grants, "staff": staff.values(),
    })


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
        if request.POST.get("return_to") == "calendar" and request.POST.get("role") == "INTERVIEWER":
            params = urlencode({k: request.POST.get(k, "") for k in ("week", "job")})
            return redirect(reverse("interviews:employer-calendar") + "?" + params)
        params = urlencode({k: request.POST.get(k, "") for k in ("company", "role")})
        return redirect(reverse("companies:staff-home") + "?" + params)
    return render(request, "companies/staff_home.html", workspace(request.user, request.GET))
