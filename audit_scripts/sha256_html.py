import hashlib
p = r"E:\desktop1\ml\AuraMachina\dataset\team_review\review_tool.html"
h = hashlib.sha256(open(p, "rb").read()).hexdigest()
print(h)
