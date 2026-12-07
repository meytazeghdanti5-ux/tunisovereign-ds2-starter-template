from rest_framework.test import APITestCase
from tunisovereign_core.models import (
    StakeholderUser,
    InternshipOffer,
    ProjectSubmission,
    Skill,
)


class SecurityPermissionsTests(APITestCase):

    def setUp(self):
        self.student = StakeholderUser.objects.create_user(
            username="security_student",
            password="TestSecurity123!",
            role="STUDENT",
        )

        self.other_student = StakeholderUser.objects.create_user(
            username="security_other_student",
            password="TestSecurity123!",
            role="STUDENT",
        )

        self.mentor = StakeholderUser.objects.create_user(
            username="security_mentor",
            password="TestSecurity123!",
            role="MENTOR",
        )

        self.admin = StakeholderUser.objects.create_user(
            username="security_admin",
            password="TestSecurity123!",
            role="UNIVERSITY_ADMIN",
        )

        self.recruiter = StakeholderUser.objects.create_user(
            username="security_recruiter",
            password="TestSecurity123!",
            role="RECRUITER",
        )

        self.skill = Skill.objects.create(
            code="sql",
            name="SQL",
        )

        self.offer = InternshipOffer.objects.create(
            reference="JOB-SECURITY",
            title="Security test",
            governorate="Tunis",
        )

        self.offer.required_skills.add(self.skill)

        self.submission = ProjectSubmission.objects.create(
            reference="SUB-SECURITY-TEST",
            student=self.student,
            offer=self.offer,
            repository_url="https://github.com/example/test",
        )

        self.base = (
            "/api/submissions/"
            + self.submission.reference
        )

    def test_anonymous_access_denied(self):
        response = self.client.get("/api/submissions/")
        self.assertEqual(response.status_code, 401)

    def test_student_cannot_access_admin(self):
        self.client.force_authenticate(user=self.student)
        response = self.client.get("/api/admin/submissions/")
        self.assertEqual(response.status_code, 403)

    def test_student_cannot_review_own_submission(self):
        self.client.force_authenticate(user=self.student)
        response = self.client.post(
            self.base + "/reviews/",
            {"skill": "sql", "decision": "APPROVED"},
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_other_student_cannot_read_consent(self):
        self.client.force_authenticate(
            user=self.other_student
        )
        response = self.client.get(
            self.base + "/consent/"
        )
        self.assertEqual(response.status_code, 404)

    def test_other_student_cannot_change_consent(self):
        self.client.force_authenticate(
            user=self.other_student
        )
        response = self.client.patch(
            self.base + "/consent/",
            {
                "authorized_recruiters": [
                    self.recruiter.username
                ]
            },
            format="json",
        )
        self.assertEqual(response.status_code, 404)

    def test_unassigned_mentor_cannot_review(self):
        self.client.force_authenticate(user=self.mentor)
        response = self.client.post(
            self.base + "/reviews/",
            {"skill": "sql", "decision": "APPROVED"},
            format="json",
        )
        self.assertEqual(response.status_code, 404)

    def test_admin_cannot_share_student_submission(self):
        self.client.force_authenticate(user=self.admin)
        response = self.client.patch(
            self.base + "/access/",
            {
                "authorized_recruiters": [
                    self.recruiter.username
                ]
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_recruiter_cannot_access_student_api(self):
        self.client.force_authenticate(user=self.recruiter)
        response = self.client.get("/api/submissions/")
        self.assertEqual(response.status_code, 403)
    def test_other_student_cannot_read_credential(self):
        self.client.force_authenticate(
            user=self.other_student
        )
        response = self.client.get(
            self.base + "/credential/"
        )
        self.assertEqual(response.status_code, 404)

    def test_other_student_cannot_verify_credential(self):
        self.client.force_authenticate(
            user=self.other_student
        )
        response = self.client.get(
            self.base + "/credential/verify/"
        )
        self.assertEqual(response.status_code, 404)

    def test_recruiter_cannot_see_unshared_submission(self):
        from rest_framework_simplejwt.tokens import AccessToken

        token = str(AccessToken.for_user(self.recruiter))

        response = self.client.post(
            "/graphql/",
            {
                "query": """
                {
                    sharedSubmissions {
                        reference
                        validatedSkills {
                            code
                        }
                        credential {
                            credentialId
                        }
                    }
                }
                """
            },
            format="json",
            HTTP_AUTHORIZATION=f"Bearer {token}",
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json().get("errors"))
        self.assertEqual(
            response.json()["data"]["sharedSubmissions"],
            [],
        )

    def test_recruiter_consent_lifecycle(self):
        from rest_framework_simplejwt.tokens import AccessToken

        token = str(AccessToken.for_user(self.recruiter))

        def recruiter_query():
            self.client.force_authenticate(user=None)

            response = self.client.post(
                "/graphql/",
                {
                    "query": """
                    {
                        sharedSubmissions {
                            reference
                        }
                    }
                    """
                },
                format="json",
                HTTP_AUTHORIZATION=f"Bearer {token}",
            )

            self.assertEqual(response.status_code, 200)
            self.assertFalse(response.json().get("errors"))

            return [
                item["reference"]
                for item in response.json()["data"][
                    "sharedSubmissions"
                ]
            ]

        # Avant le consentement
        self.assertNotIn(
            self.submission.reference,
            recruiter_query(),
        )

        # Partage par l'etudiant
        self.client.force_authenticate(user=self.student)

        response = self.client.patch(
            self.base + "/consent/",
            {
                "authorized_recruiters": [
                    self.recruiter.username
                ]
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200)

        # Pendant le consentement
        self.assertIn(
            self.submission.reference,
            recruiter_query(),
        )

        # Retrait du consentement
        self.client.force_authenticate(user=self.student)

        response = self.client.patch(
            self.base + "/consent/",
            {"authorized_recruiters": []},
            format="json",
        )

        self.assertEqual(response.status_code, 200)

        # Apres le retrait
        self.assertNotIn(
            self.submission.reference,
            recruiter_query(),
        )

    def test_student_only_sees_own_submissions(self):
        self.client.force_authenticate(
            user=self.other_student
        )

        response = self.client.get("/api/submissions/")

        self.assertEqual(response.status_code, 200)

        data = response.json()

        if isinstance(data, dict):
            data = data.get("results", [])

        references = [
            item["reference"] for item in data
        ]

        self.assertNotIn(
            self.submission.reference,
            references,
        )