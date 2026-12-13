CREATE TABLE IF NOT EXISTS support_email_deliveries (
    operation_id uuid PRIMARY KEY,
    session_id uuid REFERENCES sessions(id) ON DELETE SET NULL,
    contact_id text NOT NULL,
    status text NOT NULL CHECK (status IN ('sending', 'sent', 'unconfirmed')),
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_support_email_delivery_time
    ON support_email_deliveries (created_at);
