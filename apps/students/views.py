"""Views hồ sơ sinh viên (MD004-005, MD007-014 + CV riêng tư) với kiểm tra quyền sở hữu phía server."""
import os

from django.contrib import messages
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import CreateView, FormView, TemplateView, UpdateView

from apps.accounts.models import UserRole
from apps.accounts.permissions import RoleRequiredMixin

from .forms import (
    CertificateForm,
    PreferenceForm,
    StudentCVForm,
    StudentProfileForm,
    StudentSkillForm,
)
from .models import Certificate, Preference, StudentCV, StudentSkill
from .services import (
    get_or_create_student_profile,
    save_certificate,
    set_current_cv,
    upload_student_cv,
)


class StudentOnlyMixin(RoleRequiredMixin):
    allowed_roles = (UserRole.STUDENT,)

    def get_student_profile(self):
        return get_or_create_student_profile(self.request.user)


class StudentDashboardView(StudentOnlyMixin, TemplateView):
    template_name = "students/dashboard.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        profile = self.get_student_profile()
        ctx["profile"] = profile
        ctx["skills_count"] = profile.studentskill_set.count()
        ctx["certificates_count"] = profile.certificate_set.count()
        ctx["preferences_count"] = profile.preference_set.count()
        ctx["current_cv"] = profile.studentcv_set.filter(is_current=True).first()
        from apps.applications.models import Application, ApplicationStatus
        from apps.interviews.models import Interview, InterviewStatus
        from django.utils import timezone
        applications = Application.objects.filter(student=profile)
        upcoming = Interview.objects.filter(application__student=profile, starts_at__gte=timezone.now(), status__in=[InterviewStatus.PENDING, InterviewStatus.CONFIRMED]).filter(application__status__in=[ApplicationStatus.SUBMITTED, ApplicationStatus.REVIEWING, ApplicationStatus.INTERVIEW, ApplicationStatus.OFFERED]).select_related("application__opportunity").order_by("starts_at", "pk")
        ctx["applications_count"] = applications.count()
        ctx["interviews_count"] = upcoming.count()
        ctx["upcoming_interviews"] = list(upcoming[:5])
        ctx["profile_checklist"] = [
            ("Thông tin cá nhân", bool(profile.full_name and profile.major_id and profile.year)),
            ("Giới thiệu bản thân", bool(profile.bio)),
            ("Kỹ năng", bool(ctx["skills_count"])),
            ("CV hiện hành", bool(ctx["current_cv"])),
            ("Nguyện vọng", bool(ctx["preferences_count"])),
        ]
        ctx["profile_completed"] = sum(done for _, done in ctx["profile_checklist"])
        from apps.matching.services import recommendations
        matches = recommendations(profile)
        ctx["matching_count"] = len(matches)
        ctx["recommendations"] = matches[:10]
        return ctx


class StudentProfileView(StudentOnlyMixin, TemplateView):
    template_name = "students/profile.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        profile = self.get_student_profile()
        ctx["profile"] = profile
        ctx["skills"] = profile.studentskill_set.select_related("skill").all()
        ctx["certificates"] = profile.certificate_set.all()
        ctx["preferences"] = profile.preference_set.select_related("position").all()
        ctx["cvs"] = profile.studentcv_set.all()
        ctx["current_cv"] = profile.studentcv_set.filter(is_current=True).first()
        return ctx


class StudentProfileUpdateView(StudentOnlyMixin, UpdateView):
    form_class = StudentProfileForm
    template_name = "students/form.html"
    success_url = reverse_lazy("students:profile")

    def get_object(self, queryset=None):
        return self.get_student_profile()

    def form_valid(self, form):
        resp = super().form_valid(form)
        messages.success(self.request, "Đã cập nhật thông tin cá nhân và ảnh đại diện.")
        return resp

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["page_title"] = "Chỉnh sửa hồ sơ cá nhân"
        ctx["page_subtitle"] = "Cập nhật thông tin sinh viên, ngành học và ảnh đại diện (MD004, MD005)."
        ctx["submit_label"] = "Lưu hồ sơ"
        ctx["is_multipart"] = True
        return ctx


# --- Quản lý CV riêng tư ---
class StudentCVUploadView(StudentOnlyMixin, FormView):
    form_class = StudentCVForm
    template_name = "students/form.html"
    success_url = reverse_lazy("students:profile")

    def form_valid(self, form):
        upload_student_cv(
            student=self.get_student_profile(),
            title=form.cleaned_data["title"],
            file_obj=form.cleaned_data["file"],
        )
        messages.success(self.request, "Đã tải lên CV mới và đặt làm CV hiện hành.")
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["page_title"] = "Tải lên CV (PDF)"
        ctx["page_subtitle"] = "Tệp CV được lưu riêng tư, định dạng PDF tối đa 5 MB."
        ctx["submit_label"] = "Tải lên CV"
        ctx["is_multipart"] = True
        return ctx


class StudentCVSetCurrentView(StudentOnlyMixin, View):
    def post(self, request, pk):
        student = self.get_student_profile()
        cv = get_object_or_404(StudentCV, pk=pk, student=student)
        set_current_cv(student, cv)
        messages.success(request, f"Đã đặt \"{cv.title}\" làm CV hiện hành.")
        return redirect("students:profile")


class StudentCVDownloadView(StudentOnlyMixin, View):
    def get(self, request, pk):
        student = self.get_student_profile()
        cv = get_object_or_404(StudentCV, pk=pk, student=student)
        if not cv.file or not cv.file.storage.exists(cv.file.name):
            raise Http404("Tệp CV không tồn tại.")
        return FileResponse(
            cv.file.open("rb"),
            as_attachment=True,
            filename=os.path.basename(cv.file.name),
        )


class StudentCVDeleteView(StudentOnlyMixin, View):
    def post(self, request, pk):
        student = self.get_student_profile()
        cv = get_object_or_404(StudentCV, pk=pk, student=student)
        cv.delete()
        messages.success(request, "Đã xóa bản CV.")
        return redirect("students:profile")


# --- MD007, MD008, MD009: Bằng cấp / Chứng chỉ ---
class CertificateCreateView(StudentOnlyMixin, CreateView):
    model = Certificate
    form_class = CertificateForm
    template_name = "students/form.html"
    success_url = reverse_lazy("students:profile")

    def form_valid(self, form):
        cert = form.save(commit=False)
        cert.student = self.get_student_profile()
        save_certificate(cert, is_update=False)
        messages.success(self.request, "Đã thêm bằng cấp/chứng chỉ (đang chờ xác minh).")
        return redirect(self.success_url)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["page_title"] = "Thêm bằng cấp / chứng chỉ"
        ctx["page_subtitle"] = "Tải lên tệp minh chứng PDF/JPG/PNG tối đa 5 MB (MD007, MD009)."
        ctx["submit_label"] = "Thêm chứng chỉ"
        ctx["is_multipart"] = True
        return ctx


class CertificateUpdateView(StudentOnlyMixin, UpdateView):
    model = Certificate
    form_class = CertificateForm
    template_name = "students/form.html"
    success_url = reverse_lazy("students:profile")

    def get_queryset(self):
        return Certificate.objects.filter(student=self.get_student_profile())

    def form_valid(self, form):
        cert = form.save(commit=False)
        save_certificate(cert, is_update=True)
        messages.success(self.request, "Đã cập nhật chứng chỉ và gửi lại trạng thái chờ xác minh.")
        return redirect(self.success_url)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["certificate"] = self.object
        ctx["certificate_evidence_available"] = bool(self.object.evidence and self.object.evidence.storage.exists(self.object.evidence.name))
        ctx["page_title"] = "Cập nhật bằng cấp / chứng chỉ"
        ctx["page_subtitle"] = "Chỉnh sửa thông tin hoặc cập nhật tệp minh chứng (MD008, MD009)."
        ctx["submit_label"] = "Lưu thay đổi"
        ctx["is_multipart"] = True
        return ctx


class CertificateDeleteView(StudentOnlyMixin, View):
    def post(self, request, pk):
        cert = get_object_or_404(Certificate, pk=pk, student=self.get_student_profile())
        cert.delete()
        messages.success(request, "Đã xóa bằng cấp/chứng chỉ.")
        return redirect("students:profile")


class CertificateEvidenceDownloadView(StudentOnlyMixin, View):
    def get(self, request, pk):
        cert = get_object_or_404(Certificate, pk=pk, student=self.get_student_profile())
        try:
            if not cert.evidence or not cert.evidence.storage.exists(cert.evidence.name):
                raise FileNotFoundError
            file = cert.evidence.open("rb")
        except FileNotFoundError:
            messages.warning(request, "Không tìm thấy tệp minh chứng trong bộ lưu trữ. Vui lòng chọn tệp mới và lưu thay đổi.")
            return redirect("students:certificate-edit", pk=cert.pk)
        response = FileResponse(file, as_attachment=True, filename=os.path.basename(cert.evidence.name))
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response


# --- MD010, MD011: Kỹ năng ---
class StudentSkillCreateView(StudentOnlyMixin, CreateView):
    model = StudentSkill
    form_class = StudentSkillForm
    template_name = "students/form.html"
    success_url = reverse_lazy("students:profile")

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["student"] = self.get_student_profile()
        return kwargs

    def form_valid(self, form):
        obj = form.save(commit=False)
        obj.student = self.get_student_profile()
        obj.save()
        messages.success(self.request, "Đã thêm kỹ năng vào hồ sơ.")
        return redirect(self.success_url)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["page_title"] = "Thêm kỹ năng chuyên môn"
        ctx["page_subtitle"] = "Chọn kỹ năng từ danh mục và tự đánh giá mức độ thành thạo 1–5 (MD010, MD011)."
        ctx["submit_label"] = "Thêm kỹ năng"
        ctx["is_multipart"] = True
        return ctx


class StudentSkillUpdateView(StudentOnlyMixin, UpdateView):
    model = StudentSkill
    form_class = StudentSkillForm
    template_name = "students/form.html"
    success_url = reverse_lazy("students:profile")

    def get_queryset(self):
        return StudentSkill.objects.filter(student=self.get_student_profile())

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["student"] = self.get_student_profile()
        return kwargs

    def form_valid(self, form):
        resp = super().form_valid(form)
        messages.success(self.request, "Đã cập nhật kỹ năng.")
        return resp

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["page_title"] = "Cập nhật kỹ năng chuyên môn"
        ctx["page_subtitle"] = "Điều chỉnh mức độ thành thạo hoặc minh chứng (MD010, MD011)."
        ctx["is_multipart"] = True
        ctx["submit_label"] = "Lưu thay đổi"
        return ctx


class StudentSkillEvidenceDownloadView(StudentOnlyMixin, View):
    def get(self, request, pk):
        skill = get_object_or_404(StudentSkill, pk=pk, student=self.get_student_profile())
        if not skill.evidence or not skill.evidence.storage.exists(skill.evidence.name):
            messages.warning(request, "Tệp minh chứng không còn trong bộ lưu trữ. Vui lòng tải lại tệp.")
            return redirect("students:skill-edit", pk=skill.pk)
        return FileResponse(skill.evidence.open("rb"), as_attachment=True,
                            filename=os.path.basename(skill.evidence.name))


class StudentSkillDeleteView(StudentOnlyMixin, View):
    def post(self, request, pk):
        skill = get_object_or_404(StudentSkill, pk=pk, student=self.get_student_profile())
        skill.delete()
        messages.success(request, "Đã xóa kỹ năng khỏi hồ sơ.")
        return redirect("students:profile")


# --- MD012, MD013, MD014: Nguyện vọng ---
class PreferenceCreateView(StudentOnlyMixin, CreateView):
    model = Preference
    form_class = PreferenceForm
    template_name = "students/form.html"
    success_url = reverse_lazy("students:profile")

    def form_valid(self, form):
        pref = form.save(commit=False)
        pref.student = self.get_student_profile()
        pref.save()
        messages.success(self.request, "Đã thêm nguyện vọng học việc.")
        return redirect(self.success_url)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["page_title"] = "Thêm nguyện vọng học việc"
        ctx["page_subtitle"] = "Chọn vị trí, hình thức và địa điểm mong muốn (MD012, MD013)."
        ctx["submit_label"] = "Thêm nguyện vọng"
        return ctx


class PreferenceUpdateView(StudentOnlyMixin, UpdateView):
    model = Preference
    form_class = PreferenceForm
    template_name = "students/form.html"
    success_url = reverse_lazy("students:profile")

    def get_queryset(self):
        return Preference.objects.filter(student=self.get_student_profile())

    def form_valid(self, form):
        resp = super().form_valid(form)
        messages.success(self.request, "Đã cập nhật nguyện vọng học việc.")
        return resp

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["page_title"] = "Cập nhật nguyện vọng học việc"
        ctx["page_subtitle"] = "Chỉnh sửa tiêu chí nguyện vọng của bạn (MD014)."
        ctx["submit_label"] = "Lưu thay đổi"
        return ctx


class PreferenceDeleteView(StudentOnlyMixin, View):
    def post(self, request, pk):
        pref = get_object_or_404(Preference, pk=pk, student=self.get_student_profile())
        pref.delete()
        messages.success(request, "Đã xóa nguyện vọng học việc.")
        return redirect("students:profile")
