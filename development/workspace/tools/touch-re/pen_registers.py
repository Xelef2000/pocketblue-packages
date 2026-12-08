"""Names for retained ABI slots; no emulator dependency."""
class RegisterNames:
    def __getattr__(self, name):
        if not name.startswith("UC_ARM64_REG_"): raise AttributeError(name)
        return name
arm64_const = RegisterNames()
UC_HOOK_CODE = "unsupported-code-hook"
