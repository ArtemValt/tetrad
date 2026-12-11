ALTER TABLE tasks ADD COLUMN priority TEXT NOT NULL DEFAULT 'normal'
    CHECK (priority IN ('normal', 'high'));

CREATE INDEX idx_tasks_course_archive_created
    ON tasks(course_id, archived, created_at DESC, id DESC);
