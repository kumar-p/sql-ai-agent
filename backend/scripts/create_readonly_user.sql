-- Run once against your production database as a superuser.
-- Creates a dedicated read-only role for the SQL agent.

-- 1. Create the role
CREATE ROLE agent_readonly WITH LOGIN PASSWORD 'CHANGE_ME_BEFORE_RUNNING';

-- 2. Allow the role to connect
GRANT CONNECT ON DATABASE your_database_name TO agent_readonly;

-- 3. Allow access to the public schema
GRANT USAGE ON SCHEMA public TO agent_readonly;

-- 4. Grant SELECT on all existing tables
GRANT SELECT ON ALL TABLES IN SCHEMA public TO agent_readonly;

-- 5. Grant SELECT on any tables created in future
ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT SELECT ON TABLES TO agent_readonly;

-- Then update DATABASE_URL in your secrets to use this role:
-- postgresql://agent_readonly:CHANGE_ME@host:5432/your_database_name
