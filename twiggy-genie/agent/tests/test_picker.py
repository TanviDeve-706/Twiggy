from picker import pick, offered

LIST = """Spicy options:
Chaat Darbar 92 se Chilli Paneer (228, 58 mins)
Dosa Express 2 se Mysore Masala Dosa (272, 36 mins)
Inme se kuch try karna hai?"""

def names(message, last=LIST):
    found, quantity = pick(message, last)
    return [(d["name"], d["restaurant"]) for d in found], quantity

def test_the_choice_from_the_screenshot():
    assert names("Chaat Darbar 92 se Chilli Paneer") == ([("Chilli Paneer", "Chaat Darbar 92")], 1)

def test_other_ways_of_choosing():
    assert names("mysore masala dosa add kar do")[0] == [("Mysore Masala Dosa", "Dosa Express 2")]
    assert names("the second one")[0] == [("Mysore Masala Dosa", "Dosa Express 2")]
    assert names("do chilli paneer")[1] == 2
    assert len(names("jo available hoga woh order kar do")[0]) == len(offered(LIST)) == 2

def test_questions_and_refusals_do_not_add():
    for message in ["is chilli paneer spicy?", "chilli paneer nahi chahiye", "chilli paneer but less oily", "something spicy"]:
        assert names(message)[0] == []

def test_kar_do_is_not_the_number_two():
    assert names("order kar do chilli paneer")[1] == 1
