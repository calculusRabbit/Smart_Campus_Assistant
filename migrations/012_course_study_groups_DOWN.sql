-- Roll back automatic course grouping.
-- Refuse rollback while generated groups remain mapped.
-- Generated groups require an explicit cleanup procedure.

DO $$
BEGIN
    IF to_regclass('public.course_study_groups') IS NOT NULL THEN
        IF EXISTS (SELECT 1 FROM course_study_groups) THEN
            RAISE EXCEPTION
                'Remove automatic study groups safely before rollback';
        END IF;
    END IF;
END;
$$;

DO $$
BEGIN
    IF to_regclass('public.student_course_interests') IS NOT NULL THEN
        IF EXISTS (SELECT 1 FROM student_course_interests) THEN
            RAISE EXCEPTION 'Remove saved course interests safely before rollback';
        END IF;
    END IF;

    IF to_regclass('public.student_course_grouping_preferences') IS NOT NULL THEN
        IF EXISTS (SELECT 1 FROM student_course_grouping_preferences) THEN
            RAISE EXCEPTION 'Remove grouping preferences safely before rollback';
        END IF;
    END IF;
END;
$$;

DROP TABLE IF EXISTS course_study_groups;

DROP TABLE IF EXISTS student_course_interests;

DROP TABLE IF EXISTS student_course_grouping_preferences;

ALTER TABLE chat_conversations
    DROP CONSTRAINT IF EXISTS uq_course_group_conversation;

ALTER TABLE groups
    DROP CONSTRAINT IF EXISTS uq_course_group_identity;

ALTER TABLE courses
    DROP CONSTRAINT IF EXISTS uq_course_group_course_department;

ALTER TABLE departments
    DROP CONSTRAINT IF EXISTS uq_course_group_department_school;
