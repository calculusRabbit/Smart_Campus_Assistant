BEGIN;

-- review trigger now also removes the uploaded document
 -- so a review closed any other way (SQL, scripts) can't leave an enrollment PDF behind
 
CREATE OR REPLACE FUNCTION delete_auth_documents()
RETURNS TRIGGER AS $$
BEGIN
    NEW.documents := NULL;
    DELETE FROM Authentication_documents WHERE authentication_id = NEW.authentication_id;

    IF NEW.status = 'denied' THEN
        UPDATE Students
        SET account_denied = account_denied + 1
        WHERE student_id = NEW.student_id;
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

COMMIT;