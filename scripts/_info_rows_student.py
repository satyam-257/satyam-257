def _info_rows(prof, gh, st, langs):
    return [
        ("Role", "B.Tech CSE (Data Science) Student"),
        ("Now", "Learning & building projects"),
        ("Focus", "Python, JavaScript, ML fundamentals"),
        ("Uptime", "{0} on GitHub".format(_uptime(prof["created_at"])) if prof.get("created_at") else "-"),
        ("Langs", " · ".join(list(langs)[:3]) or "-"),
        ("Education", "B.Tech CSE (Data Science)"),
        ("GitHub", "{0} repos · {1} ★".format(prof.get("public_repos", "-"), prof.get("stars", "-"))),
        ("Contributions", "{0:,} in the last year".format(st.get("total", 0))),
        ("Activities", "{0} active days".format(st.get("active_days", 0))),
        ("Solved", "{0}d streak · {1}d best".format(st.get("current_streak", 0), st.get("longest_streak", 0))),
    ]
