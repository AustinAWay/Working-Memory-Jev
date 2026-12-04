"""Source and learner context shared by Jev prompt builders."""


def learner_profile(profile):
    return {
        'goal': profile.get('goal', ''),
        'known_concepts': profile.get('known_concepts', ''),
        'presentation': profile.get('presentation', ''),
        'reading_grade': profile.get('reading_grade', 6),
    }
