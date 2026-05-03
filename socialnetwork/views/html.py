from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from socialnetwork import api
from socialnetwork.api import _get_social_network_user
from socialnetwork.models import SocialNetworkUsers
from socialnetwork.serializers import PostsSerializer
from fame.models import ExpertiseAreas
from socialnetwork.api import join_community as join_api
from socialnetwork.api import leave_community as leave_api
from socialnetwork.api import bullshitters as bullshitters_api


@require_http_methods(["GET"])
@login_required
def timeline(request):
    user = _get_social_network_user(request.user)

    #  Set default: community_mode = False if not set yet
    if "community_mode" not in request.session:
        request.session["community_mode"] = False
    community_mode = request.session["community_mode"]

    # 🔎 Get search/filter inputs from GET request
    keyword = request.GET.get("search", "")
    published = request.GET.get("published", True)
    error = request.GET.get("error", None)

    #  Get eligible communities (those with fame >= Super Pro and user not already in them)
    from fame.models import Fame, FameLevels, ExpertiseAreas
    super_pro_value = FameLevels.objects.get(name="Super Pro").numeric_value
    qualified_fame = Fame.objects.filter(user=user, fame_level__numeric_value__gte=super_pro_value)
    eligible_communities = ExpertiseAreas.objects.filter(
        id__in=qualified_fame.values_list("expertise_area", flat=True)
    ).exclude(id__in=user.communities.values_list("id", flat=True))

    #  Use search or timeline API based on keyword
    if keyword:
        posts = api.search(keyword, published=published)
    else:
        posts = api.timeline(user, published=published, community_mode=community_mode)

    context = {
        "posts": PostsSerializer(posts, many=True).data,
        "searchkeyword": keyword or "",
        "error": error,
        "followers": list(api.follows(user).values_list('id', flat=True)),
        "user": user,
        "community_mode": community_mode,
        "eligible_communities": eligible_communities,
    }

    return render(request, "timeline.html", context=context)

@require_http_methods(["POST"])
@login_required
def follow(request):
    user = _get_social_network_user(request.user)
    user_to_follow = SocialNetworkUsers.objects.get(id=request.POST.get("user_id"))
    api.follow(user, user_to_follow)
    return redirect(reverse("sn:timeline"))


@require_http_methods(["POST"])
@login_required
def unfollow(request):
    user = _get_social_network_user(request.user)
    user_to_unfollow = SocialNetworkUsers.objects.get(id=request.POST.get("user_id"))
    api.unfollow(user, user_to_unfollow)
    return redirect(reverse("sn:timeline"))


@require_http_methods(["POST"])
@login_required
def toggle_community_mode(request):
    #  Flip current mode (False → True, or True → False)
    request.session["community_mode"] = not request.session.get("community_mode", False)
    return redirect("socialnetwork:timeline")



@require_http_methods(["GET"])
@login_required
def similar_users(request):
    user = _get_social_network_user(request.user)  # this will get TOM Petersson for me aaaaa
    # qset = api.similar_users(user)
    return render(request, "similar_users.html", {"similar_users": api.similar_users(user)})

@require_http_methods(["POST"])
@login_required
def join_community(request):
    user = _get_social_network_user(request.user)
    community_id = request.POST.get("community_id")
    if community_id:
        try:
            community = ExpertiseAreas.objects.get(id=community_id)
            join_api(user, community)
        except ExpertiseAreas.DoesNotExist:
            pass
    return redirect("socialnetwork:timeline")


@require_http_methods(["POST"])
@login_required
def leave_community(request):
    user = _get_social_network_user(request.user)
    community_id = request.POST.get("community_id")
    if community_id:
        try:
            community = ExpertiseAreas.objects.get(id=community_id)
            if community in user.communities.all():
                leave_api(user, community)
        except ExpertiseAreas.DoesNotExist:
            pass
    return redirect("socialnetwork:timeline")




@require_http_methods(["GET"])
@login_required
def bullshitters(request):
    return render(request, 'bullshitters.html', {'bullshitter_dict': bullshitters_api()})

