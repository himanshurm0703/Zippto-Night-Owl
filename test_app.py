from streamlit.testing.v1 import AppTest

a = AppTest.from_file("app.py", default_timeout=40).run()
assert not a.exception
for page in a.radio[0].options:
    a.radio[0].set_value(page).run()
    assert not a.exception, page
    if page == "Performance":
        for i, v in enumerate(["Hyderabad", "Night", 8, "control"]):
            a.sidebar.selectbox[i].set_value(v).run()
            assert not a.exception
        print([m.value for m in a.metric])
        assert len(a.metric) == 6
        assert a.metric[0].value == "287"
    if page == "Ask the data":
        a.chat_input[0].set_value("Compare margin by city").run()
        assert not a.exception and a.dataframe
    print("PASS", page)
