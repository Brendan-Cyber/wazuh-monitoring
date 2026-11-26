$ErrorActionPreference = "Stop"

$securePassword = Read-Host "Indexer password to hash" -AsSecureString
$passwordPointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($securePassword)

try {
    $env:WAZUH_PASSWORD_TO_HASH = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($passwordPointer)
    $hashOutput = & docker run --rm `
        --env WAZUH_PASSWORD_TO_HASH `
        --entrypoint /bin/bash `
        wazuh/wazuh-indexer:4.14.0 `
        -lc 'JAVA_HOME=/usr/share/wazuh-indexer/jdk /usr/share/wazuh-indexer/plugins/opensearch-security/tools/hash.sh -env WAZUH_PASSWORD_TO_HASH'

    if ($LASTEXITCODE -ne 0) {
        throw "The Indexer container failed to generate a password hash."
    }

    $hash = ($hashOutput | Select-Object -Last 1).Trim()
    if ($hash -notmatch '^\$2[aby]\$12\$') {
        throw "The Indexer returned an invalid bcrypt hash."
    }

    Write-Output $hash
}
finally {
    Remove-Item Env:\WAZUH_PASSWORD_TO_HASH -ErrorAction SilentlyContinue
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($passwordPointer)
}
