#!/usr/bin/env python3
"""Adapt UniXNU/AppleAuthStore PR #12 sources for the macOS 27.3 (arm64e) build."""
import os
import sys
from pathlib import Path

root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path.cwd()
os.chdir(root)

# 1. Adapt scripts/build-compat.py for macOS arm64e + persistent Data-volume install_name
p_compat = Path('scripts/build-compat.py')
s = p_compat.read_text(encoding='utf-8')
s = s.replace("'iphoneos'", "'macosx'")
s = s.replace('arm64-ios, arm64e-ios', 'arm64-macos, arm64e-macos')
s = s.replace("'/usr/lib/libunixnu_apple_auth_store.dylib'",
              "'/Library/Application Support/UniXNU/AppleAuthStore/libunixnu_apple_auth_store.dylib'")
p_compat.write_text(s, encoding='utf-8')

# 2. Adapt scripts/build-anisetted.py for macOS arm64e SDK
p_ani = Path('scripts/build-anisetted.py')
s2 = p_ani.read_text(encoding='utf-8')
s2 = s2.replace("'iphoneos'", "'macosx'")
s2 = s2.replace('arm64e-apple-ios27.0', 'arm64e-apple-macos15.0')
s2 = s2.replace('arm64e-apple-ios17.0', 'arm64e-apple-macos15.0')
p_ani.write_text(s2, encoding='utf-8')

# 3. Adapt sapd/scripts/build-sapd.py & nacd/scripts/build-nacd.py for macOS pure arm64 SDK
#    (Unicorn JIT requires non-PAC arm64)
p_sapd = Path('sapd/scripts/build-sapd.py')
s3 = p_sapd.read_text(encoding='utf-8')
s3 = s3.replace("'iphoneos'", "'macosx'")
s3 = s3.replace('arm64-apple-ios17.0', 'arm64-apple-macos15.0')
s3 = s3.replace('arm64-apple-ios27.0', 'arm64-apple-macos15.0')
p_sapd.write_text(s3, encoding='utf-8')

p_nacd = Path('nacd/scripts/build-nacd.py')
if p_nacd.is_file():
    s4 = p_nacd.read_text(encoding='utf-8')
    s4 = s4.replace("'iphoneos'", "'macosx'")
    s4 = s4.replace('arm64-apple-ios27.0', 'arm64-apple-macos15.0')
    s4 = s4.replace('arm64-apple-ios17.0', 'arm64-apple-macos15.0')
    p_nacd.write_text(s4, encoding='utf-8')

# 4. Adapt compat_policy.h & AppleAuthStoreCompat.mm for macOS 27.3 process names
#    (iOS uses "AppStore" / "Preferences", whereas macOS uses "App Store" / "appstoreagent" /
#     "System Settings" / "AppleIDSettings" / "com.apple.iCloudHelper" / "storeuid" / "commerce")
p_pol = Path('compat/compat_policy.h')
sp = p_pol.read_text(encoding='utf-8')
sp = sp.replace(
    '\t\t"AppStore",\n\t\t"accountsd",',
    '\t\t"AppStore",\n\t\t"App Store",\n\t\t"appstoreagent",\n\t\t"storeuid",\n\t\t"storekitagent",\n\t\t"storeaccountd",\n\t\t"storeassetd",\n\t\t"storedownloadd",\n\t\t"commerce",\n\t\t"accountsd",',
)
sp = sp.replace(
    '\t\t"AppStore",\n\t\t"Preferences",',
    '\t\t"AppStore",\n\t\t"App Store",\n\t\t"appstoreagent",\n\t\t"Preferences",\n\t\t"System Settings",\n\t\t"AppleIDSettings",\n\t\t"com.apple.iCloudHelper",\n\t\t"storeuid",\n\t\t"storekitagent",\n\t\t"storeaccountd",\n\t\t"commerce",',
)
sp = sp.replace(
    'strcmp(client_id, "com.apple.Preferences") == 0 ||',
    'strcmp(client_id, "com.apple.Preferences") == 0 ||\n\t       strcmp(client_id, "com.apple.systempreferences") == 0 ||\n\t       strcmp(client_id, "com.apple.systempreferences.AppleIDSettings") == 0 ||',
)
p_pol.write_text(sp, encoding='utf-8')

p_mm = Path('compat/AppleAuthStoreCompat.mm')
sm = p_mm.read_text(encoding='utf-8')
if '#include <ifaddrs.h>' not in sm:
    sm = '#include <ifaddrs.h>\n#include <net/if_dl.h>\n' + sm
anchor = '\tconst char *pn = getprogname();\n\tif (pn != NULL && *pn != \'\\0\') {\n\t\tstrlcpy(g_proc, pn, sizeof(g_proc));\n\t}\n'
assert anchor in sm, 'Missing getprogname() anchor in AppleAuthStoreCompat.mm'
alias_block = anchor + (
    '\tif (strcmp(g_proc, "App Store") == 0 || strcmp(g_proc, "appstoreagent") == 0) {\n'
    '\t\tstrlcpy(g_proc, "AppStore", sizeof(g_proc));\n'
    '\t} else if (strcmp(g_proc, "System Settings") == 0 ||\n'
    '\t           strcmp(g_proc, "AppleIDSettings") == 0 ||\n'
    '\t           strcmp(g_proc, "com.apple.iCloudHelper") == 0) {\n'
    '\t\tstrlcpy(g_proc, "Preferences", sizeof(g_proc));\n'
    '\t}\n'
)
if 'strcmp(g_proc, "App Store") == 0' not in sm:
    sm = sm.replace(anchor, alias_block, 1)

# 4b. Inject fallback X-Apple-Client-App-Name & X-Apple-I-Client-Bundle-Id on GSA requests
#     when absent (prevents GSA -20970 rejection on macOS 27.3).
gsa_mreq_anchor = '\t\t[mreq setValue:gsaDevId forHTTPHeaderField:@"X-Apple-I-Provisioning-Device-Id"];\n'
if gsa_mreq_anchor in sm and 'if (!isIcloud) {' not in sm:
    sm = sm.replace(
        gsa_mreq_anchor,
        gsa_mreq_anchor + (
            '\t\tif (!isIcloud) {\n'
            '\t\t\tif ([mreq valueForHTTPHeaderField:@"X-Apple-Client-App-Name"] == nil) {\n'
            '\t\t\t\t[mreq setValue:@"akd" forHTTPHeaderField:@"X-Apple-Client-App-Name"];\n'
            '\t\t\t}\n'
            '\t\t\tif ([mreq valueForHTTPHeaderField:@"X-Apple-I-Client-Bundle-Id"] == nil) {\n'
            '\t\t\t\t[mreq setValue:@"com.apple.akd" forHTTPHeaderField:@"X-Apple-I-Client-Bundle-Id"];\n'
            '\t\t\t}\n'
            '\t\t}\n'
        ),
        1,
    )
gsa_hdrs_anchor = '\t\t\t\trw_dict_set_key_ci(mHdrs, @"X-Mme-Device-Id", gsaDevId);\n'
if gsa_hdrs_anchor in sm and 'rw_dict_set_key_ci(mHdrs, @"X-Apple-Client-App-Name"' not in sm:
    sm = sm.replace(
        gsa_hdrs_anchor,
        gsa_hdrs_anchor + (
            '\t\t\t\tif (rw_dict_get_key_ci(mHdrs, @"X-Apple-Client-App-Name") == nil) {\n'
            '\t\t\t\t\trw_dict_set_key_ci(mHdrs, @"X-Apple-Client-App-Name", @"akd");\n'
            '\t\t\t\t}\n'
            '\t\t\t\tif (rw_dict_get_key_ci(mHdrs, @"X-Apple-I-Client-Bundle-Id") == nil) {\n'
            '\t\t\t\t\trw_dict_set_key_ci(mHdrs, @"X-Apple-I-Client-Bundle-Id", @"com.apple.akd");\n'
            '\t\t\t\t}\n'
        ),
        1,
    )

# 4c. On macOS, root daemons (apsd) have no default user keychain; pass kSecImportToMemoryOnly
#     via dlsym so SecPKCS12Import loads apns_identity.p12 strictly in memory (avoids -25307).
p12_compat_anchor = '\t\tNSDictionary *opts = @{\n\t\t\t(__bridge id)kSecImportExportPassphrase : (p12Pass != nil ? p12Pass : @""),\n\t\t};'
if p12_compat_anchor in sm:
    sm = sm.replace(
        p12_compat_anchor,
        '\t\tNSMutableDictionary *opts = [@{\n'
        '\t\t\t(__bridge id)kSecImportExportPassphrase : (p12Pass != nil ? p12Pass : @""),\n'
        '\t\t} mutableCopy];\n'
        '#if TARGET_OS_OSX\n'
        '\t\tCFStringRef *mk = (CFStringRef *)dlsym(RTLD_DEFAULT, "kSecImportToMemoryOnly");\n'
        '\t\topts[(mk != NULL && *mk != NULL) ? (__bridge id)*mk : @"kSecImportToMemoryOnly"] = @YES;\n'
        '#endif',
        1,
    )
# 5. Hook +[AMSDevice deviceGUID] on macOS when en0 is not IOPrimaryInterface
hook_anchor = '\t\tcnt += rw_hook_method("AMSPurchaseRequestEncoder", "encodeRequest", false, (IMP)hook_ams_encode_purchase, (IMP *)&orig_ams_encode_purchase) ? 1 : 0;\n'
assert hook_anchor in sm, 'Missing AMSPurchaseRequestEncoder anchor in AppleAuthStoreCompat.mm'
guid_fn = (
    '\nstatic NSString *(*orig_ams_device_guid)(id, SEL);\n'
    'static NSString *hook_ams_device_guid(id self, SEL _cmd) {\n'
    '\tNSString *orig = orig_ams_device_guid != NULL ? orig_ams_device_guid(self, _cmd) : nil;\n'
    '\tif ([orig isKindOfClass:[NSString class]] && orig.length >= 12) return orig;\n'
    '\tstatic NSString *cachedGuid = nil;\n'
    '\tstatic dispatch_once_t onceToken;\n'
    '\tdispatch_once(&onceToken, ^{\n'
    '\t\tstruct ifaddrs *ifap = NULL;\n'
    '\t\tif (getifaddrs(&ifap) == 0 && ifap != NULL) {\n'
    '\t\t\tfor (struct ifaddrs *ifa = ifap; ifa != NULL; ifa = ifa->ifa_next) {\n'
    '\t\t\t\tif (ifa->ifa_name == NULL || strcmp(ifa->ifa_name, "en0") != 0) continue;\n'
    '\t\t\t\tif (ifa->ifa_addr == NULL || ifa->ifa_addr->sa_family != AF_LINK) continue;\n'
    '\t\t\t\tconst struct sockaddr_dl *sdl = (const struct sockaddr_dl *)ifa->ifa_addr;\n'
    '\t\t\t\tif (sdl->sdl_alen == 6) {\n'
    '\t\t\t\t\tconst uint8_t *m = (const uint8_t *)LLADDR(sdl);\n'
    '\t\t\t\t\tif (m[0] || m[1] || m[2] || m[3] || m[4] || m[5]) {\n'
    '\t\t\t\t\t\tcachedGuid = [NSString stringWithFormat:@"%02X%02X%02X%02X%02X%02X", m[0], m[1], m[2], m[3], m[4], m[5]];\n'
    '\t\t\t\t\t\tbreak;\n'
    '\t\t\t\t\t}\n'
    '\t\t\t\t}\n'
    '\t\t\t}\n'
    '\t\t\tfreeifaddrs(ifap);\n'
    '\t\t}\n'
    '\t\tif (cachedGuid == nil) {\n'
    '\t\t\tNSData *sd = [NSData dataWithContentsOfFile:@"/private/var/db/unixnu-auth/adi/state.json"];\n'
    '\t\t\tif (sd != nil) {\n'
    '\t\t\t\tNSDictionary *j = [NSJSONSerialization JSONObjectWithData:sd options:0 error:nil];\n'
    '\t\t\t\tNSString *hw = [j isKindOfClass:[NSDictionary class]] ? j[@"hw_hex"] : nil;\n'
    '\t\t\t\tif ([hw isKindOfClass:[NSString class]] && hw.length >= 12) cachedGuid = [[hw substringToIndex:12] uppercaseString];\n'
    '\t\t\t}\n'
    '\t\t}\n'
    '\t});\n'
    '\treturn cachedGuid;\n'
    '}\n'
)
if 'hook_ams_device_guid' not in sm:
    pos = sm.find(hook_anchor)
    fn_start = sm.rfind('\nstatic void\n', 0, pos)
    sm = sm[:fn_start] + '\n' + guid_fn + sm[fn_start:]
    sm = sm.replace(hook_anchor, hook_anchor + '\t\tcnt += rw_hook_method("AMSDevice", "deviceGUID", true, (IMP)hook_ams_device_guid, (IMP *)&orig_ams_device_guid) ? 1 : 0;\n', 1)
decl = 'static id rw_dict_get_key_ci(NSDictionary *dict, NSString *key);\n'
if decl not in sm:
    decl_anchor = '#define SAPD_SIGN_URL "http://127.0.0.1:8099/sign"\n'
    if decl_anchor in sm:
        sm = sm.replace(decl_anchor, decl + decl_anchor, 1)
p_mm.write_text(sm, encoding='utf-8')

# 6. Adapt nacd/redwood_nacd.mm for macOS SecPKCS12Import:
#    non-empty passphrase ("unixnu-apns") + kSecImportToMemoryOnly=@YES + 0600 root:wheel
p_nac_mm = Path('nacd/redwood_nacd.mm')
if p_nac_mm.is_file():
    sn = p_nac_mm.read_text(encoding='utf-8')
    if '<dlfcn.h>' not in sn:
        sn = sn.replace('#include <IOKit/IOKitLib.h>',
                        '#include <IOKit/IOKitLib.h>\n#include <dlfcn.h>\n#include <TargetConditionals.h>', 1)
    sn = sn.replace(
        'constexpr const char* kApnsP12Primary = "/private/var/db/unixnu-auth/apns_identity.p12";',
        'constexpr const char* kApnsP12Primary = "/private/var/db/unixnu-auth/apns_identity.p12";\n'
        'constexpr const char* kApnsPassPrimary = "/private/var/db/unixnu-auth/apns_identity.pass";\n'
        '#if TARGET_OS_OSX\nconstexpr const char* kApnsDefaultPass = "unixnu-apns";\n'
        '#else\nconstexpr const char* kApnsDefaultPass = "";\n#endif', 1)
    sn = sn.replace(
        '    NSDictionary* opts = @{\n      (__bridge id)kSecImportExportPassphrase : (passStr ?: @""),\n    };',
        '    NSMutableDictionary* opts = [@{\n      (__bridge id)kSecImportExportPassphrase : (passStr ?: @""),\n    } mutableCopy];\n'
        '#if TARGET_OS_OSX\n'
        '    CFStringRef* mk = reinterpret_cast<CFStringRef*>(dlsym(RTLD_DEFAULT, "kSecImportToMemoryOnly"));\n'
        '    opts[(mk && *mk) ? (__bridge id)*mk : @"kSecImportToMemoryOnly"] = @YES;\n#endif', 1)
    sn = sn.replace(
        '    if (validate_p12_with_security(raw, "", info, &verr)) {',
        '    std::string pass = kApnsDefaultPass; Bytes pr;\n'
        '    if (read_file_bytes(kApnsPassPrimary, 256, pr)) {\n'
        '      pass.assign(pr.begin(), pr.end());\n'
        '      while (!pass.empty() && (pass.back()==\'\\n\'||pass.back()==\'\\r\'||pass.back()==\' \')) pass.pop_back();\n'
        '    }\n    if (validate_p12_with_security(raw, pass, info, &verr)) {', 1)
    sn = sn.replace('cert_der, priv_pkcs1, "", "Apple Push Services", p12);',
                    'cert_der, priv_pkcs1, kApnsDefaultPass, "Apple Push Services", p12);', 1)
    sn = sn.replace('if (!validate_p12_with_security(p12, "", info, &res.error)) {',
                    'if (!validate_p12_with_security(p12, kApnsDefaultPass, info, &res.error)) {', 1)
    sn = sn.replace(
        '      bool ok1 = write_file_atomic_owned(kApnsP12Primary, p12.data(), p12.size(),\n                                         0600, kMobileUid, kMobileGid);\n'
        '      bool ok2 = write_file_atomic_owned(kApnsP12Fallback, p12.data(), p12.size(),\n                                         0600, kMobileUid, kMobileGid);',
        '#if TARGET_OS_OSX\n      bool ok1 = write_file_atomic_owned(kApnsP12Primary, p12.data(), p12.size(), 0600, 0, 0);\n'
        '      bool ok2 = false;\n      if (ok1 && kApnsDefaultPass[0]) { std::string pl = std::string(kApnsDefaultPass) + "\\n"; '
        '(void)write_file_atomic_owned(kApnsPassPrimary, pl.data(), pl.size(), 0600, 0, 0); }\n#else\n'
        '      bool ok1 = write_file_atomic_owned(kApnsP12Primary, p12.data(), p12.size(), 0600, kMobileUid, kMobileGid);\n'
        '      bool ok2 = write_file_atomic_owned(kApnsP12Fallback, p12.data(), p12.size(), 0600, kMobileUid, kMobileGid);\n#endif', 1)
    sn = sn.replace(
        '      (void)unlink("/private/var/db/unixnu-auth/apns_identity.pass");',
        '#if !TARGET_OS_OSX\n      (void)unlink("/private/var/db/unixnu-auth/apns_identity.pass");\n#endif', 1)
    p_nac_mm.write_text(sn, encoding='utf-8')

print('[OK] Adapted build scripts + macOS 27.3 aliases + GSA headers + AMSDevice.deviceGUID + SecPKCS12Import')
