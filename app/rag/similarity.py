import numpy as np

def cosine_similarity(vector1, vector2):

    v1 = np.array(vector1, dtype=float)
    v2 = np.array(vector2, dtype=float)

    norm1 = np.linalg.norm(v1)
    norm2 = np.linalg.norm(v2)

    if norm1 == 0 or norm2 ==0:
        return 0.0

    return np.dot(v1,v2)/(norm1*norm2)

