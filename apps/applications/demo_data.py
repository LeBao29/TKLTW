
from django.db import transaction

from apps.accounts.models import User
from apps.applications.test_helpers import (
    create_test_student,
    create_test_company,
    create_test_opportunity,
)


@transaction.atomic
def create_demo_data():

    emails = [
        "student1@example.com",
        "student2@example.com",
        "employer1@example.com",
        "employer2@example.com",
    ]

    if User.objects.filter(email__in=emails).exists():
        print("Demo accounts already exist. Stop.")
        return

    student1 = create_test_student(index=1)
    student2 = create_test_student(index=2)

    company1 = create_test_company(index=1)
    company2 = create_test_company(index=2)

    opportunity1 = create_test_opportunity(
        company=company1,
        index=1,
    )

    opportunity2 = create_test_opportunity(
        company=company2,
        index=2,
    )

    print("=" * 50)
    print("DEMO DATA CREATED SUCCESSFULLY")
    print("=" * 50)

    print("Student 1:", student1.user.email)
    print("Student 2:", student2.user.email)

    print("Employer 1:", company1.user.email)
    print("Employer 2:", company2.user.email)

    print("Opportunity 1 ID:", opportunity1.pk)
    print("Opportunity 2 ID:", opportunity2.pk)

    print("=" * 50)
