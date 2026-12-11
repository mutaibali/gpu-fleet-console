EXPECTED = 200
DESCRIPTION = "Allocate one GPU and release it (two HTTP requests per iteration)"


def prepare(app):
    # Match the maximum concurrency so the benchmark measures successful requests.
    app_path = app.directory.name + "/test.sqlite3"
    from app import connect

    with connect(app_path) as db:
        db.execute("UPDATE pools SET capacity=64 WHERE name='mesa-a100'")


def step(app, i):
    code, result = app.request({"action":"allocate","pool":"mesa-a100","owner":f"test-{i}","units":1})
    if code != 201:
        return code
    return app.request({"action":"release","id":result["id"]})[0]
