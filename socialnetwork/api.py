from django.db.models import Q, Exists, OuterRef, When, IntegerField, FloatField, Count, ExpressionWrapper, Case, Value, F, Prefetch
from collections import defaultdict

from fame.models import Fame, FameLevels, FameUsers, ExpertiseAreas
from socialnetwork.models import Posts, SocialNetworkUsers
import math


# general methods independent of html and REST views
# should be used by REST and html views


def _get_social_network_user(user) -> SocialNetworkUsers:
    """Given a FameUser, gets the social network user from the request. Assumes that the user is authenticated."""
    try:
        user = SocialNetworkUsers.objects.get(id=user.id)
    except SocialNetworkUsers.DoesNotExist:
        raise PermissionError("User does not exist")
    return user


def timeline(user: SocialNetworkUsers, start: int = 0, end: int = None, published=True, community_mode=False):
    """Get the timeline of the user. Assumes that the user is authenticated."""

    if community_mode:
        user_communities = set(user.communities.all())
        # Get posts tagged with any of the user's communities
        posts = Posts.objects.filter(
            expertise_area_and_truth_ratings__in=user_communities
        ).distinct().order_by("-submitted")
        # Filter in Python for strict criteria
        filtered_post_ids = []
        for post in posts:
            post_expertise_areas = set(post.expertise_area_and_truth_ratings.all())
            author_communities = set(post.author.communities.all())
            # At least one expertise area is a community of both user and author
            exists_valid_community = any(
                ea in user_communities and ea in author_communities for ea in post_expertise_areas
            )
            if exists_valid_community and (post.published or post.author == user):
                filtered_post_ids.append(post.id)
        posts = Posts.objects.filter(id__in=filtered_post_ids).order_by("-submitted")
        
    else:
        # in standard mode, posts of followed users are displayed
        _follows = user.follows.all()
        posts = Posts.objects.filter(
            (Q(author__in=_follows) & Q(published=published)) | Q(author=user)
        ).order_by("-submitted")
    if end is None:
        return posts[start:]
    else:
        return posts[start:end+1]
def search(keyword: str, start: int = 0, end: int = None, published=True):
    """Search for all posts in the system containing the keyword. Assumes that all posts are public"""
    posts = Posts.objects.filter(
        Q(content__icontains=keyword)
        | Q(author__email__icontains=keyword)
        | Q(author__first_name__icontains=keyword)
        | Q(author__last_name__icontains=keyword),
        published=published,
    ).order_by("-submitted")
    if end is None:
        return posts[start:]
    else:
        return posts[start:end+1]


def follows(user: SocialNetworkUsers, start: int = 0, end: int = None):
    """Get the users followed by this user. Assumes that the user is authenticated."""
    _follows = user.follows.all()
    if end is None:
        return _follows[start:]
    else:
        return _follows[start:end+1]


def followers(user: SocialNetworkUsers, start: int = 0, end: int = None):
    """Get the followers of this user. Assumes that the user is authenticated."""
    _followers = user.followed_by.all()
    if end is None:
        return _followers[start:]
    else:
        return _followers[start:end+1]


def follow(user: SocialNetworkUsers, user_to_follow: SocialNetworkUsers):
    """Follow a user. Assumes that the user is authenticated. If user already follows the user, signal that."""
    if user_to_follow in user.follows.all():
        return {"followed": False}
    user.follows.add(user_to_follow)
    user.save()
    return {"followed": True}


def unfollow(user: SocialNetworkUsers, user_to_unfollow: SocialNetworkUsers):
    """Unfollow a user. Assumes that the user is authenticated. If user does not follow the user anyway, signal that."""
    if user_to_unfollow not in user.follows.all():
        return {"unfollowed": False}
    user.follows.remove(user_to_unfollow)
    user.save()
    return {"unfollowed": True}


def submit_post(
    user: SocialNetworkUsers,
    content: str,
    cites: Posts = None,
    replies_to: Posts = None,
):
    # Create the new post instance
    post = Posts.objects.create(
        content=content,
        author=user,
        cites=cites,
        replies_to=replies_to,
    )
 
    # Determine expertise areas and whether any part is AI-classified as "bullshit"
    at_least_one_contains_bullshit, _expertise_areas = (
        post.determine_expertise_areas_and_truth_ratings()
    )

    # Initial assumption: publish unless the AI flags it as "bullshit"
    post.published = not at_least_one_contains_bullshit
    redirect_to_logout = False


    #  T1: Additional block — check if user has negative fame in any of the areas
    # If so, override the AI's truth rating and don't publish the post

    post_expertise_areas = [epa["expertise_area"] for epa in _expertise_areas]
    if Fame.objects.filter(user=user, expertise_area__in=post_expertise_areas, fame_level__numeric_value__lt=0).exists():
        post.published = False


    #  T2: Fame adjustments for negatively-rated posts
    #  T4: Auto-remove user from communities if fame drops below "Super Pro"

    super_pro_value = FameLevels.objects.get(name="Super Pro").numeric_value

    for epa in _expertise_areas:
        expertise_area = epa.get("expertise_area")
        truth_rating = epa.get("truth_rating")

        # Only proceed if there's a negative truth rating
        if not expertise_area or not truth_rating or truth_rating.numeric_value >= 0:
            continue

        try:
            # T2a: User already has fame — lower it
            fame_entry = Fame.objects.get(user=user, expertise_area=expertise_area)
            try:
                new_level = fame_entry.fame_level.get_next_lower_fame_level()
                fame_entry.fame_level = new_level
                fame_entry.save()

                # T4: If fame drops below Super Pro, remove from community
                if new_level.numeric_value < super_pro_value and expertise_area in user.communities.all():
                    user.communities.remove(expertise_area)

            except ValueError:
                # T2c: Fame cannot be lowered → ban user
                user.is_active = False
                user.save()

                # Unpublish all their posts
                Posts.objects.filter(author=user).update(published=False)

                # Signal that they should be redirected to logout
                redirect_to_logout = True

        except Fame.DoesNotExist:
            # T2b: No fame entry → create one with "Confuser" level
            confuser_level = FameLevels.objects.get(name="Confuser")
            Fame.objects.create(user=user, expertise_area=expertise_area, fame_level=confuser_level)

    # Finalize and save the post
    post.save()

    # Return post status, expertise analysis, and redirect flag
    return {"published": post.published, "id": post.id}, _expertise_areas, redirect_to_logout


def rate_post(
    user: SocialNetworkUsers, post: Posts, rating_type: str, rating_score: int
):
    """Rate a post. Assumes that the user is authenticated. If user already rated the post with the given rating_type,
    update that rating score."""
    user_rating = None
    try:
        user_rating = user.userratings_set.get(post=post, rating_type=rating_type)
    except user.userratings_set.model.DoesNotExist:
        pass

    if user == post.author:
        raise PermissionError(
            "User is the author of the post. You cannot rate your own post."
        )

    if user_rating is not None:
        # update the existing rating:
        user_rating.rating_score = rating_score
        user_rating.save()
        return {"rated": True, "type": "update"}
    else:
        # create a new rating:
        user.userratings_set.add(
            post,
            through_defaults={"rating_type": rating_type, "rating_score": rating_score},
        )
        user.save()
        return {"rated": True, "type": "new"}


def fame(user: SocialNetworkUsers):
    """Get the fame of a user. Assumes that the user is authenticated."""
    try:
        user = SocialNetworkUsers.objects.get(id=user.id)
    except SocialNetworkUsers.DoesNotExist:
        raise ValueError("User does not exist")

    return user, Fame.objects.filter(user=user)


def bullshitters():
    """Return a Python dictionary mapping each existing expertise area in the fame profiles to a list of the users
    having negative fame for that expertise area. Each list should contain Python dictionaries as entries with keys
    ``user'' (for the user) and ``fame_level_numeric'' (for the corresponding fame value), and should be ranked, i.e.,
    users with the lowest fame are shown first, in case there is a tie, within that tie sort by date_joined
    (most recent first). Note that expertise areas with no expert may be omitted.
    """


    # expertise area relations with shitty users (negative fame)
    bad_expertise = (Fame.objects.filter(fame_level__numeric_value__lt = 0)
                     .order_by('fame_level__numeric_value', '-user__date_joined'))

    bullshitter = {}  # empty dict

    for item in bad_expertise:
        expertise = item.expertise_area    #single expertise area

        if expertise not in bullshitter:
            bullshitter[expertise] = []
            bullshitter[expertise].append({
                "user": item.user,
                "fame_level_numeric": item.fame_level.numeric_value
            })
            continue

        bullshitter[expertise].append({
            "user": item.user,
            "fame_level_numeric": item.fame_level.numeric_value,
        })


        # print(bullshitter) #testing

    return bullshitter # dict returned


def join_community(user: SocialNetworkUsers, community: ExpertiseAreas):
    """Join a specified community. Note that this method does not check whether the user is eligible for joining the
    community.
    """
    if not hasattr(user, 'communities') or user.communities is None:
        raise AttributeError("user.communities is not set. Ensure the test or environment provides this relationship.")
    user.communities.add(community)
    return {"joined": True}


def leave_community(user: SocialNetworkUsers, community: ExpertiseAreas):
    """Leave a specified community."""
    if not hasattr(user, 'communities') or user.communities is None:
        raise AttributeError("user.communities is not set. Ensure the test or environment provides this relationship.")
    user.communities.remove(community)
    return {"left": True}


def similar_users(user: SocialNetworkUsers):
    # 1. Getting our current user's fame values
    user_fame_profiles = Fame.objects.filter(user=user)
    user_expertise = {f.expertise_area_id: f.fame_level.numeric_value for f in user_fame_profiles}

    #  Empty Qset if user has no expertise areas
    if not user_expertise:
        return SocialNetworkUsers.objects.none()

        # 2. Loop through other users and compute similarity
    similar_users_list = []

    for other in SocialNetworkUsers.objects.exclude(pk=user.pk):
        other_expertise = Fame.objects.filter(user=other).select_related("expertise_area", "fame_level")
        E_j = {f.expertise_area_id: f.fame_level.numeric_value for f in other_expertise}

        common = set(user_expertise) & set(E_j)

        # nothing in common expertise areas  so we skipp
        if not common:
            continue

        similarity = 0
        # Calculate similarity based on common expertise areas
        # If the difference in fame values is less than or equal to 100, count it
        for epa in common:
            if abs(user_expertise[epa] - E_j[epa]) <= 100:  # Formula from description
                similarity += 1
        similarity /= len(user_expertise)

        if similarity > 0:
            similar_users_list.append((other.pk, similarity))

    # If no similar users found, return empty QuerySet
    if not similar_users_list:
        return SocialNetworkUsers.objects.none()

    # 3.building Qset with similarity field
    whens = [When(pk=pk, then=Value(sim)) for pk, sim in similar_users_list]
    qs = SocialNetworkUsers.objects.filter(pk__in=[pk for pk, _ in similar_users_list]).annotate(
        similarity=Case(*whens, default=Value(0), output_field=FloatField())
    ).order_by('-similarity', '-date_joined')

    return qs