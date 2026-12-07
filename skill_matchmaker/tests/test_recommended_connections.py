"""Basis path tests for SRS 3.1.12 Generate Recommended Connections."""

from django.test import TestCase
from django.urls import reverse

from skill_matchmaker.models import Connection, Skill, User, UserSkill


class RecommendedConnectionsTests(TestCase):
    """The page checks login, whether the viewer has skills, then whether any members match.

    These three decisions span LoginRequiredMixin, RecommendedConnectionsView and its
    template. The page has four outcome paths. Ranking is checked on the results path.
    """

    def setUp(self):
        self.user = User.objects.create_user("viewer@example.com")
        self.url = reverse("recommended_connections")
        self.client.force_login(self.user)

    def test_anonymous_users_must_log_in(self):
        """Path 1: an anonymous visitor is redirected to login."""
        self.client.logout()
        self.assertRedirects(self.client.get(self.url), f"{reverse('login')}?next={self.url}")

    def test_connections_page_links_to_recommendations(self):
        self.assertContains(self.client.get(reverse("connections")), f'href="{self.url}"')

    def test_member_without_skills_is_prompted_to_add_one(self):
        """Path 2: the member has no skills, so the page offers the Skills link."""
        response = self.client.get(self.url)
        self.assertContains(
            response,
            f'<a class="button" href="{reverse("skills")}">Add a skill</a>',
            html=True,
        )
        self.assertNotIn("members", response.context)

    def test_skills_without_matches_show_the_empty_result(self):
        """Path 3: the member has skills but nobody matches."""
        piano = Skill.objects.create(name="Piano", category="Music")
        self.user.skills.create(skill=piano, skill_type=UserSkill.SkillType.SOUGHT)
        self.assertContains(self.client.get(self.url), "No matching members yet.")

    def test_ranks_complementary_skills_then_mutual_connections_and_excludes_existing_pairs(self):
        """Path 4: eligible members match, so the page lists them in ranked order."""
        piano = Skill.objects.create(name="Piano", category="Music")
        guitar = Skill.objects.create(name="Guitar", category="Music")
        offered = UserSkill.SkillType.OFFERED
        sought = UserSkill.SkillType.SOUGHT
        accepted = Connection.Status.ACCEPTED
        self.user.skills.create(skill=piano, skill_type=sought)
        self.user.skills.create(skill=piano, skill_type=offered)
        self.user.skills.create(skill=guitar, skill_type=offered)

        no_mutual = User.objects.create_user("no-mutual@example.com")
        no_mutual.skills.create(skill=piano, skill_type=offered)
        mutual = User.objects.create_user("mutual@example.com")
        mutual.skills.create(skill=piano, skill_type=offered)
        mutual.skills.create(skill=piano, skill_type=sought)
        mutual_only_seeks = User.objects.create_user("mutual-seeks@example.com")
        mutual_only_seeks.skills.create(skill=guitar, skill_type=sought)
        # Create the strongest match last so creation order cannot satisfy the ranking check.
        best = User.objects.create_user("best@example.com")
        best.skills.create(skill=piano, skill_type=offered)
        best.skills.create(skill=guitar, skill_type=sought)

        for label in ("connected", "incoming", "outgoing", "inactive"):
            member = User.objects.create_user(f"{label}@example.com", is_active=label != "inactive")
            member.skills.create(skill=piano, skill_type=offered)
            match label:
                case "connected":
                    Connection.objects.create(from_user=member, to_user=self.user, status=accepted)
                    Connection.objects.create(from_user=mutual, to_user=member, status=accepted)
                    Connection.objects.create(
                        from_user=member, to_user=mutual_only_seeks, status=accepted
                    )
                    Connection.objects.create(from_user=member, to_user=no_mutual)
                case "incoming":
                    Connection.objects.create(from_user=member, to_user=self.user)
                    Connection.objects.create(from_user=member, to_user=no_mutual, status=accepted)
                case "outgoing":
                    Connection.objects.create(from_user=self.user, to_user=member)
        same_direction = User.objects.create_user("same-direction@example.com")
        same_direction.skills.create(skill=guitar, skill_type=offered)

        response = self.client.get(self.url)
        self.assertEqual(
            list(response.context["members"]), [best, mutual, mutual_only_seeks, no_mutual]
        )
        self.assertContains(response, f'href="{best.get_absolute_url()}"')

    def test_recommended_member_has_a_connect_button(self):
        piano = Skill.objects.create(name="Piano", category="Music")
        self.user.skills.create(skill=piano, skill_type=UserSkill.SkillType.SOUGHT)
        member = User.objects.create_user("teacher@example.com")
        member.skills.create(skill=piano, skill_type=UserSkill.SkillType.OFFERED)

        response = self.client.get(self.url)

        self.assertContains(response, f'action="{reverse("connect", args=[member.pk])}"')
        self.assertContains(response, '<button type="submit">Connect</button>', html=True)
