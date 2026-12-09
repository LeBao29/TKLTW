from django.urls import path
from . import views
urlpatterns = [path("", views.schedule, name="bao_schedule"), path("save/", views.save, name="bao_save"), path("remove/", views.remove, name="bao_remove")]

from . import extra_views as extra
urlpatterns += [path("preference/",extra.preference,name="bao_preference"),path("edit/<int:index>/",extra.edit,name="bao_edit"),path("shifts/",extra.shifts,name="bao_shifts"),path("shifts/<int:index>/remove/",extra.remove_shift),path("import/",extra.upload),path("import/confirm/",extra.confirm),path("comparison/",extra.comparison)]

from . import application_views as application
urlpatterns += [path("opportunities/",application.opportunity,name="bao_opportunity"),path("opportunities/apply/",application.apply),path("opportunities/proposal/decide/",application.decide),path("employer/",application.employer,name="bao_employer"),path("employer/proposal/send/",application.send_proposal)]

from . import matching_views as matching
urlpatterns += [path("matching/",matching.matching,name="bao_matching"),path("matching/feedback/<int:job_id>/",matching.feedback),path("matching/candidates/",matching.candidates)]

from . import search_views as search
urlpatterns += [path("search/",search.search,name="bao_search"),path("search/<int:job_id>/save/",search.save),path("search/<int:job_id>/apply/",search.apply)]
