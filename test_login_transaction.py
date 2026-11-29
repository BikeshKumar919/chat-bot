
from backend.services.login_transaction_service import (
    create_login_transaction,
    consume_login_transaction
)

# Step 1: Create a login transaction
login_data = create_login_transaction()

state = login_data["state"]

print("Login transaction created successfully")

# Step 2: Consume the transaction
transaction = consume_login_transaction(state)

assert transaction is not None
assert "nonce" in transaction
assert "code_verifier" in transaction

print("Transaction retrieved and decrypted successfully")

# Step 3: Try consuming the same transaction again
second_attempt = consume_login_transaction(state)

assert second_attempt is None

print("One-time consumption verified successfully")

print("\nAll login transaction tests passed!")
