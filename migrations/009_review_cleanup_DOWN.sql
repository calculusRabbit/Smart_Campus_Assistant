BEGIN;

 
CREATE OR REPLACE FUNCTION delete_auth_documents()
RETURNS TRIGGER AS $$
BEGIN
    NEW.documents := NULL;
    IF NEW.status = 'denied' THEN
		UPDATE Students 
        SET account_denied = account_denied+1 
        WHERE student_id = NEW.student_id;
    END IF;
	
	RETURN NEW;
END;
$$ LANGUAGE plpgsql;

COMMIT;