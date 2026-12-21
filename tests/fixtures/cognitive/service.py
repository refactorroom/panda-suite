def approve(request, actor):
    if request["status"] != "pending":
        raise ValueError("terminal")
    return {**request, "status": "approved"}
