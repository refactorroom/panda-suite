def allowed(signed_in, owner):
    return signed_in or owner
