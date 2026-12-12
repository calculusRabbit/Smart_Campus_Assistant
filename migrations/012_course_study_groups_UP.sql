-- Automatic course grouping.
-- Students must explicitly opt in before automatic membership.

CREATE TABLE student_course_grouping_preferences (
    student_id INTEGER PRIMARY KEY
        REFERENCES students(student_id) ON DELETE CASCADE,

    enabled BOOLEAN NOT NULL DEFAULT FALSE,

    updated_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE student_course_interests (
    student_id INTEGER NOT NULL
        REFERENCES students(student_id) ON DELETE CASCADE,

    course_id INTEGER NOT NULL
        REFERENCES courses(course_id) ON DELETE CASCADE,

    auto_join_allowed BOOLEAN NOT NULL DEFAULT TRUE,

    created_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    updated_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (student_id, course_id)
);

CREATE INDEX idx_student_course_interests_matching
    ON student_course_interests (course_id, student_id)
    WHERE auto_join_allowed = TRUE;

COMMENT ON TABLE student_course_grouping_preferences IS
    'Explicit student consent for automatic course grouping.';

COMMENT ON TABLE student_course_interests IS
    'Structured course interests, independent of general interests.';

COMMENT ON COLUMN student_course_interests.auto_join_allowed IS
    'False prevents automatic rejoining until explicitly enabled.';

-- Map each university course to one automatically managed group.

CREATE TABLE course_study_groups (
    school_id INTEGER NOT NULL
        REFERENCES schools(school_id),

    course_id INTEGER NOT NULL
        REFERENCES courses(course_id),

    group_id INTEGER NOT NULL UNIQUE
        REFERENCES groups(group_id),

    conversation_id BIGINT NOT NULL UNIQUE
        REFERENCES chat_conversations(conversation_id),

    created_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (school_id, course_id)
);

COMMENT ON TABLE course_study_groups IS
    'Maps university courses to system-managed study groups and chats.';

COMMENT ON COLUMN course_study_groups.group_id IS
    'Associated university group managed by the course matching service.';

COMMENT ON COLUMN course_study_groups.conversation_id IS
    'Associated group conversation managed by the course matching service.';

-- Composite keys support university-consistent references.

ALTER TABLE departments
    ADD CONSTRAINT uq_course_group_department_school
    UNIQUE (department_id, school_id);

ALTER TABLE courses
    ADD CONSTRAINT uq_course_group_course_department
    UNIQUE (course_id, department_id);

ALTER TABLE groups
    ADD CONSTRAINT uq_course_group_identity
    UNIQUE (group_id, school_id, department_id, group_type);

ALTER TABLE chat_conversations
    ADD CONSTRAINT uq_course_group_conversation
    UNIQUE (conversation_id, school_id, conversation_type);

ALTER TABLE course_study_groups
    ADD COLUMN department_id INTEGER NOT NULL,

    ADD COLUMN group_type TEXT NOT NULL DEFAULT 'class',

    ADD COLUMN conversation_type TEXT NOT NULL DEFAULT 'group',

    ADD CONSTRAINT chk_course_group_type
        CHECK (group_type = 'class'),

    ADD CONSTRAINT chk_course_group_conversation_type
        CHECK (conversation_type = 'group'),

    ADD CONSTRAINT fk_course_group_department_school
        FOREIGN KEY (department_id, school_id)
        REFERENCES departments (department_id, school_id),

    ADD CONSTRAINT fk_course_group_course_department
        FOREIGN KEY (course_id, department_id)
        REFERENCES courses (course_id, department_id),

    ADD CONSTRAINT fk_course_group_identity
        FOREIGN KEY (group_id, school_id, department_id, group_type)
        REFERENCES groups (group_id, school_id, department_id, group_type),

    ADD CONSTRAINT fk_course_group_conversation
        FOREIGN KEY (
            conversation_id,
            school_id,
            conversation_type
        )
        REFERENCES chat_conversations (
            conversation_id,
            school_id,
            conversation_type
        );

COMMENT ON COLUMN course_study_groups.department_id IS
    'Department used to enforce course and university consistency.';
