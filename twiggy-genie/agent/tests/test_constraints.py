import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from constraints import extract_constraints

def test_eta_is_not_budget():
    assert extract_constraints('something spicy within 30 minutes')[0] is None
    assert extract_constraints('arrives in 25 minutes')[0] is None
    assert extract_constraints('within 30 minutes')[2] == 30

def test_explicit_budget():
    assert extract_constraints('spicy veg under ₹300')[0] == 300
    assert extract_constraints('budget is 450')[0] == 450

def test_allergy_in_free_text():
    assert extract_constraints("I'm allergic to soy")[1] == ['soy']
    assert extract_constraints('no peanuts please')[1] == ['peanut']
    assert extract_constraints('I am not allergic to soy')[1] == []

def test_diet_constraints():
    assert extract_constraints('I am vegetarian')[3] == 'veg'
    assert extract_constraints('I want non-veg')[3] == 'nonveg'
    assert extract_constraints('I want non-vegetarian food')[3] == 'nonveg'
    assert extract_constraints('I am not vegetarian')[3] == 'nonveg'
    assert extract_constraints('no non-veg please')[3] == 'veg'
    assert extract_constraints('Jain food please')[3] == 'jain'

def test_more_allergy_phrasings():
    assert extract_constraints('dairy-free dinner')[1] == ['dairy']
    assert extract_constraints('jain food, gluten free')[1] == ['gluten']
    assert extract_constraints('I am allergic to peanuts and soy')[1] == ['peanut', 'soy']
    assert extract_constraints('mujhe peanut allergy hai')[1] == ['peanut']

def test_other_people_do_not_set_my_diet():
    assert extract_constraints('my friend is jain, I want chicken')[3] is None

def test_only_a_clear_yes_approves():
    from server import is_yes
    assert all(is_yes(t) for t in ['yes', 'Yes please!', 'haan', 'haan order kar do', 'हाँ', 'confirm'])
    assert not any(is_yes(t) for t in ['yes but make it mild', 'no', 'ok', 'haan lekin paneer hata do', 'yesterday', "don't place it"])

def test_new_request_drops_old_time_limit():
    from constraints import combine_constraints
    first='something spicy that arrives in 30 minutes'
    assert combine_constraints([first,'make it two'])[2]==30
    assert combine_constraints([first,'kuch spicy khila do under 500'])[2] is None

def test_allergy_words_and_unknown_allergy():
    from constraints import unreadable_allergy
    assert extract_constraints('I am allergic to cashews')[1] == ['tree_nut']
    assert extract_constraints('kaju se allergy hai')[1] == ['tree_nut']
    assert extract_constraints('no maida please')[1] == ['gluten']
    assert unreadable_allergy('I have a mushroom allergy')
    assert not unreadable_allergy('I have no allergies')
    assert not unreadable_allergy('peanut allergy')
