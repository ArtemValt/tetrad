-- The trim characters match Python str.strip(), including nonbreaking spaces.
CREATE TABLE courses (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE CHECK (
        typeof(name) = 'text' AND instr(name, char(0)) = 0
        AND length(name) BETWEEN 1 AND 80
        AND name = trim(name, char(
            9,10,11,12,13,28,29,30,31,32,133,160,5760,8192,8193,8194,8195,
            8196,8197,8198,8199,8200,8201,8202,8232,8233,8239,8287,12288
        ))
    )
);

CREATE TABLE tasks (
    id INTEGER PRIMARY KEY,
    course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE RESTRICT,
    title TEXT NOT NULL CHECK (
        typeof(title) = 'text' AND instr(title, char(0)) = 0
        AND length(title) BETWEEN 1 AND 120
        AND title = trim(title, char(
            9,10,11,12,13,28,29,30,31,32,133,160,5760,8192,8193,8194,8195,
            8196,8197,8198,8199,8200,8201,8202,8232,8233,8239,8287,12288
        ))
    ),
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'completed')),
    archived INTEGER NOT NULL DEFAULT 0 CHECK (archived IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE TABLE completion_events (
    task_id INTEGER PRIMARY KEY REFERENCES tasks(id) ON DELETE RESTRICT,
    completed_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
) WITHOUT ROWID;
