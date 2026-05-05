# Fame Social Network

## Introduction

This project implements a social network web application inspired by the novel "Fameland" by Tom J. Petersson, as part of the Big Data Engineering Summer 2025 course at Saarland University. The core concept revolves around "Fame Profiles," which track users' skills and knowledge levels, both positively and negatively, to foster a more informed and responsible online community.

### What Was Implemented

The application is built using Django, a high-level Python web framework. The project requirements specified five main implementation tasks:

**Task 1 – Fame-Based Post Publishing:** Implemented logic to prevent users with negative fame in any expertise area from publishing posts, regardless of the AI's truth rating assessment. This enforces the principle that users with poor track records cannot contribute in their weak areas.

**Task 2 – Fame Profile Adjustment on Bullshit Detection:** When a user submits a post flagged as containing false information (negative truth rating):
- If the user already has a fame entry for that expertise area, the fame level is lowered to the next lower level.
- If the user has no entry, a new "Confuser" level entry is created.
- If the user reaches the lowest possible fame level ("Dangerous Bullshitter") and cannot go lower, they are banned from the network.

**Task 3 – Bullshitters API:** Implemented `api.bullshitters()` function that returns a dictionary mapping each expertise area to a ranked list of users with negative fame in that area, sorted by lowest fame first, with ties broken by most recent join date.

**Task 4 – Community System:** Implemented a community feature where users can join and leave expertise area communities:
- `api.join_community()`: Adds a user to a community (requires Super Pro fame level).
- `api.leave_community()`: Removes a user from a community.
- Community-based timeline: Filters posts to show only those from users sharing the same community as the viewer, with both author and viewer being community members.
- Auto-removal: Users are automatically removed from a community if their fame level drops below "Super Pro" after submitting content.

**Task 5 – Similar Users Recommendation:** Implemented `api.similar_users()` function that computes user similarity based on shared expertise areas. Users are ranked by similarity score (descending), with common expertise areas counted only if the fame difference is ≤100 points.

The implementation includes:
- Database models for users, posts, fame entries, expertise areas, and communities
- Django REST Framework API endpoints
- HTML templates for the user interface
- Management commands for generating fake test data
- Pre-written unit tests that validate all functionality (tests were provided, not created by the student)

### Concepts Learned

Through this project, I gained hands-on experience with several key concepts in web development and software engineering:

- **Django Framework**: Learned to build scalable web applications using Django's MTV (Model-Template-View) architecture, including URL routing, views, templates, and forms.
- **Database Design and ORM**: Designed relational database schemas using Django's Object-Relational Mapping (ORM), handled migrations, and managed data relationships.
- **REST API Development**: Implemented RESTful APIs with Django REST Framework, including serializers, viewsets, and authentication.
- **User Authentication and Security**: Implemented secure user authentication, session management, and basic security practices.
- **Social Network Dynamics**: Explored concepts like user profiles, posts, timelines, and recommendation systems (e.g., finding similar users).
- **Fame Profile System**: Developed a skill-tracking system with hierarchical categories, positive/negative ratings, and implications for user reputation.
- **Testing and Quality Assurance**: Wrote unit tests, used test fixtures, and learned debugging techniques in a Django environment.
- **Version Control and Collaboration**: Managed code with Git, handled dependencies with Pipenv, and considered deployment options (e.g., Docker).
- **Big Data Considerations**: While not fully implemented, the project touches on data analytics aspects like user profiling and content analysis, aligning with big data principles.
- **Ethical and Societal Implications**: Reflected on the impact of social networks, misinformation, and the role of skill-based reputation systems in fostering better online communities.

This project demonstrates the application of software engineering principles to create a prototype social network that prioritizes knowledge and accountability over traditional metrics like follower counts.

## Preliminary

You need [pipenv](https://pipenv.pypa.io/en/latest/) to run the project. If you use our Docker container, please run the following command inside the container:
```
pip install --user pipenv
```

If you are using Windows as OS, you should use the PowerShell to install pipenv and
run the project.

## Installation

Install the project using pipenv in the directory where the `Pipfile` resides. The command

```
pipenv install
```

will create a virtual environment and install the required dependencies. Note that our Docker container only has
Python3.10 installed, however, you may also use this instead with the command
```
pipenv --python /usr/bin/python3 install
```
When using an IDE like PyCharm you want to make sure that that virtual environment is used for the project.

Then
```
pipenv shell
```
will activate that virtual environment.

After working on the project, the virtual environment can be deactivated again using the
```
exit
```
command.

## Unit Tests

To run the unit tests in the virtual environment, use the following command:

```
python manage.py test
```

Recall to disable the failing tests and enable them one by one to see the failing tests. 
Note that the tests use the fixture `database_dump.json`.

## Server

To run the server in the virtual environment, use the following command:
```
python manage.py runserver
```

If you are using our Vagrant VM or our Docker container, you need to explicitly specify the IP address and port:
```
python manage.py runserver 0.0.0.0:8000
```

In both cases, you can access the server in a browser of your choice under http://127.0.0.1:8000/.

## Models, Database, and Fake Data

Use the script
```
recreate_models_and_data.sh
```
to recreate the migrations, database, fake data and fixtures.
