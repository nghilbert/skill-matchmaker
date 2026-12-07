# Home page view:
# this protected view opens for authenticated users, displays the home template,
# and prepares post data for the page after a successful login.
# authenticated users reach this view after login and return to login after logout.
from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import ListView

from ..models import Post


class HomeView(LoginRequiredMixin, ListView):
    # Only authenticated users may open the home page.
    model = Post
    # The template receives this queryset under the more readable "posts" name.
    context_object_name = "posts"
    template_name = "skill_matchmaker/index.html"

    def get_context_data(self, **kwargs):
        # Start with the normal ListView context, which includes the posts queryset.
        context = super().get_context_data(**kwargs)
        for post in context["posts"]:
            # Attach reaction and share data to each post for use by the template.
            post.reaction_list = post.reaction_summary(self.request.user)
            post.share_url = self.request.build_absolute_uri(post.get_absolute_url())
        return context
