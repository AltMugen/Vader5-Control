"""Release-specific planner declarations for reconstructed firmware."""
# Reviewed releases retain the factory version numbers.
# Tagged sources and release SHA256SUMS were checked separately.
# https://api.github.com/repos/savely-krasovsky/flydigi-vader-5-pro-fw/commits/v0.1.0
# Exact assets/digests from the published release. A local planner declaration
# is intentionally NOT equivalent to upstream signing or Go verification.
UPSTREAM_PIN = {
    'F5-Main.bin': ('92ca30450cd7f777b1acbb9e53549c73be3ca00d262a7735b346b8a1304ae8d0',139356,'main','7.2.2.8'),
    'F5-RF.bin': ('d5e28a3afd1e81b44e1e14db4b5ba3b317c640202b7da3c414bb1b6b022a294d',26884,'rf','1.0.4.8'),
    'F5-Dongle.bin': ('4125da812481f35e69272c31c93f265ab161b8fd77ba2c106f6f263371ae7411',26340,'dongle','0.4.8.5'),
}
UPSTREAM_COMMIT = 'f49e6ff6bd8111784b9c7a26f873e3da695cfd9f'
# https://github.com/savely-krasovsky/flydigi-vader-5-pro-fw/releases/tag/v0.2.0
# SHA256SUMS (234 bytes): eb8c5906d8b1e49bdca9bb36941240f912d2f5230b44186d657ee354edecbbd0
# RF is also in AltMugen preview 2. A digest alone cannot identify its publisher.
UPSTREAM_RELEASES = {
    'v0.1.0': (UPSTREAM_COMMIT, UPSTREAM_PIN),
    'v0.2.0': ('d4e65399ae75634da441c61aa1a1ad5a55b77ba3', {
        'F5-Main.bin': ('a561f11e1f0821438c2d951732f1977db64ec61e7a7ec04799247e0585b806a9',140076,'main','7.2.2.8'),
        'F5-RF.bin': ('41b8bcc5e2433391064bfb24c9187e3c6ba44986a49809a4fcbb22b984a3291f',27476,'rf','1.0.4.8'),
        'F5-Dongle.bin': ('ad9166eeba422356cb173def03e6d941bba02516fcb7666094da8846c6456a4f',27124,'dongle','0.4.8.5'),
    }),
}


def upstream_version(source, tag, name, sha, size, role):
    if source == 'upstream' and tag in UPSTREAM_RELEASES:
        pin = UPSTREAM_RELEASES[tag][1].get(name)
        if pin and pin[:3] == (sha, size, role):
            return pin[3]
    return ''
