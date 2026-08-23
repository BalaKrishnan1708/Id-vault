from pymongo import MongoClient

# Update with your actual connection string and database name
client = MongoClient("mongodb+srv://svceinfosys:vEGJB7tNuBYYhFSE@cluster0.zllqqkq.mongodb.net/")
db = client['collection1']  # Use your actual DB name

# Remove the problematic fields from all certificate documents
db.certificate.update_many(
    {},
    {"$unset": {"block_number": "", "blockchain_tx_hash": ""}}
)

print("Cleaned up extra fields from all certificate documents.")
