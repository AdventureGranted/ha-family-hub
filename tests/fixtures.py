"""One hub answer for the made-up household, The Parkers."""

URL = "http://hub.local:3000"
KEY = "fh_test_key_0123456789"

STATE = {
    "householdId": "house-1",
    "household": "The Parkers",
    "revision": 7,
    "day": "2027-01-01",
    "part": "MORNING",
    "lists": [
        {
            "personId": "alex",
            "name": "Alex",
            "kind": "ADULT",
            "items": [
                {
                    "id": "brush",
                    "title": "Brush teeth",
                    "done": True,
                    "part": "MORNING",
                    "parts": ["MORNING", "NIGHT"],
                    "dueDay": None,
                    "overdue": False,
                    "extra": "ignored",
                },
                {
                    "id": "trash",
                    "title": "Take out the trash",
                    "done": False,
                    "part": None,
                    "parts": [],
                    "dueDay": "2027-01-02",
                    "overdue": False,
                },
            ],
        },
        {"personId": "sam", "name": "Sam", "kind": "CHILD", "items": []},
        {
            "personId": "family",
            "name": "Family",
            "kind": "GROUP",
            "items": [
                {
                    "id": "dishes",
                    "title": "Run the dishwasher",
                    "done": False,
                    "part": None,
                    "parts": [],
                    "dueDay": None,
                    "overdue": False,
                }
            ],
        },
    ],
}
