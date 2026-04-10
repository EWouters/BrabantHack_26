###############################################################################
# DECODED from incident_bundle/cache/b.dat (base64)
# Role: File encryption -- XOR + shift + magic header
###############################################################################

def transform(data, key):
    xored = bytes([b ^ key for b in data])
    shifted = bytes([(b + 3) % 256 for b in xored])
    return b"PKG\x01" + shifted
