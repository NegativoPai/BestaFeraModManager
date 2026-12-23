"""Assinaturas de verdade, geradas com o ssh-keygen do OpenSSH para os testes.

Chaves só de teste (a privada não está no repositório nem é necessária). Para refazer:
    ssh-keygen -t ed25519 -N "" -f a
    ssh-keygen -Y sign -f a -n bestafera-modmanager-release somas.txt
"""

import hashlib

from bestafera_modmanager.nucleo.atualizacoes import NOME_INSTALADOR

NOME = NOME_INSTALADOR
SETUP = b"instalador da versao nova"
SHA = hashlib.sha256(SETUP).hexdigest()

CHAVE_CONFIADA = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIJGtxKovCAUBmGibnv84F6eOZl5noEKtei48wusiUq/s teste-confiada"
CHAVE_ESTRANHA = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIGSVjP7KOSMvviCigW3PhXYVhtRLxfF2xk7NK6ZJI9DO teste-estranha"

SOMAS = ("# versao: v9.9.9\n%s  %s\n" % (SHA, NOME)).encode()
SOMAS_OUTRO_HASH = ("# versao: v9.9.9\n%s  %s\n" % ("b" * 64, NOME)).encode()
SOMAS_SEM_VERSAO = ("%s  %s\n" % (SHA, NOME)).encode()

ASSINATURA = b"""-----BEGIN SSH SIGNATURE-----
U1NIU0lHAAAAAQAAADMAAAALc3NoLWVkMjU1MTkAAAAgka3Eqi8IBQGYaJue/zgXp45mXm
egQq16LjzC6yJSr+wAAAAcYmVzdGFmZXJhLW1vZG1hbmFnZXItcmVsZWFzZQAAAAAAAAAG
c2hhNTEyAAAAUwAAAAtzc2gtZWQyNTUxOQAAAEAeSfsknvySbOchmpGmTBEsmSy4ZYWG+4
wHLfuFYQDa7AU/aorfDzEpHFj/Cte2iiWJQgNToL63bYtMpQlpDQsK
-----END SSH SIGNATURE-----
"""
ASSINATURA_OUTRO_HASH = b"""-----BEGIN SSH SIGNATURE-----
U1NIU0lHAAAAAQAAADMAAAALc3NoLWVkMjU1MTkAAAAgka3Eqi8IBQGYaJue/zgXp45mXm
egQq16LjzC6yJSr+wAAAAcYmVzdGFmZXJhLW1vZG1hbmFnZXItcmVsZWFzZQAAAAAAAAAG
c2hhNTEyAAAAUwAAAAtzc2gtZWQyNTUxOQAAAEAcBJNpYiN23ZXSIVVjRExGyWp51ybRLx
uLttCrQe+byijWBLev3fJRKk2IZjqH+C4SdB8YCE2S/SoXdCAgawoI
-----END SSH SIGNATURE-----
"""
ASSINATURA_SEM_VERSAO = b"""-----BEGIN SSH SIGNATURE-----
U1NIU0lHAAAAAQAAADMAAAALc3NoLWVkMjU1MTkAAAAgka3Eqi8IBQGYaJue/zgXp45mXm
egQq16LjzC6yJSr+wAAAAcYmVzdGFmZXJhLW1vZG1hbmFnZXItcmVsZWFzZQAAAAAAAAAG
c2hhNTEyAAAAUwAAAAtzc2gtZWQyNTUxOQAAAEDS5PIjNpqp+YCGHM8RrzzTlgm/A808Pz
hfMOKDjmneL/ZQYjNTzb9sebHTG95WLDE9LUtOSCoPLd6Qp9k0Yr0C
-----END SSH SIGNATURE-----
"""
# mesma chave e mesmo arquivo, mas com o namespace "git" (como num commit assinado)
ASSINATURA_OUTRO_NAMESPACE = b"""-----BEGIN SSH SIGNATURE-----
U1NIU0lHAAAAAQAAADMAAAALc3NoLWVkMjU1MTkAAAAgka3Eqi8IBQGYaJue/zgXp45mXm
egQq16LjzC6yJSr+wAAAADZ2l0AAAAAAAAAAZzaGE1MTIAAABTAAAAC3NzaC1lZDI1NTE5
AAAAQDl7rACJ8L+69KaLbFv4bTvdB6+s03XlERbq7cGWtWvczMfHQo13Yz4UcPcnzPxj/q
zXCY1vXIfPt0c3ScKddQU=
-----END SSH SIGNATURE-----
"""
# namespace certo, chave que o app não conhece
ASSINATURA_CHAVE_ESTRANHA = b"""-----BEGIN SSH SIGNATURE-----
U1NIU0lHAAAAAQAAADMAAAALc3NoLWVkMjU1MTkAAAAgZJWM/so5Iy++IKKBbc+FdhWG1E
vF8XbGTs0rpkkj0M4AAAAcYmVzdGFmZXJhLW1vZG1hbmFnZXItcmVsZWFzZQAAAAAAAAAG
c2hhNTEyAAAAUwAAAAtzc2gtZWQyNTUxOQAAAEA/nMXKEt/v/TDg8owhF3wj+0ZGA69Mfd
LgS6SxrtW76PLCQucwLn5izMYCYpoGxN0dugsuVhX/HaqmW6FHKCcG
-----END SSH SIGNATURE-----
"""
