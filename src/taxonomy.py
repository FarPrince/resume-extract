"""Static template fields for things ATS job-application forms commonly
ask that a resume normally doesn't contain. Seeded once into the data
store on first run (see store.seed_templates)."""

from parser import make_entry, make_field, make_group

PERSONAL_INFO_TEMPLATE_FIELDS = [
    ("preferred_name", "Preferred Name"),
    ("pronouns", "Pronouns"),
    ("address_line1", "Address Line 1"),
    ("address_line2", "Address Line 2"),
    ("postal_code", "Postal Code"),
    ("country", "Country"),
    ("linkedin_url", "LinkedIn URL"),
    ("github_url", "GitHub URL"),
    ("portfolio_url", "Portfolio URL"),
]

APPLICATION_QUESTIONS_FIELDS = [
    ("work_authorization", "Work Authorization"),
    ("visa_sponsorship", "Require Visa Sponsorship"),
    ("willing_to_relocate", "Willing to Relocate"),
    ("willing_to_travel", "Willing to Travel"),
    ("remote_preference", "Remote/Hybrid/Onsite Preference"),
    ("desired_salary", "Desired Salary"),
    ("availability_start_date", "Availability / Start Date"),
    ("notice_period", "Notice Period"),
    ("employment_type_preference", "Employment Type Preference"),
    ("how_did_you_hear", "How Did You Hear About Us"),
    ("previously_employed_here", "Previously Employed Here"),
    ("currently_employed", "Currently Employed"),
    ("years_of_experience", "Years of Experience"),
]


def personal_info_template_fields(start_order=0):
    fields = []
    for i, (key, label) in enumerate(PERSONAL_INFO_TEMPLATE_FIELDS):
        fields.append(make_field(key, label, "", source="template", order=start_order + i))
    return fields


def build_application_questions_group():
    fields = [
        make_field(f"application-questions__{key}", label, "", source="template", order=i)
        for i, (key, label) in enumerate(APPLICATION_QUESTIONS_FIELDS)
    ]
    entry = make_entry("application-questions", "Application Questions", fields)
    return make_group(
        "application-questions", "Application Questions", "manual", False, None, [entry]
    )
