param([ValidateSet('authorize','check','send')][string]$Mode = 'check')
$ErrorActionPreference = 'Stop'
try {
    $config = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'settings.json') -Raw -Encoding utf8 | ConvertFrom-Json
    $mailbox = $config.mailbox
    if (-not $mailbox) { throw '请在 settings.json 中填写 mailbox。' }
    if (-not (Get-Module -ListAvailable Microsoft.Graph.Authentication)) {
        if ($Mode -ne 'authorize') { throw '请先运行“授权邮箱”完成 Microsoft 登录。' }
        Install-PSResource -Name Microsoft.Graph.Authentication -Repository PSGallery -Scope CurrentUser -TrustRepository -ErrorAction Stop
    }
    Import-Module Microsoft.Graph.Authentication
    if ($Mode -eq 'authorize') {
        Write-Host "请按下方微软提示，在浏览器中使用 $mailbox 完成登录。"
        Connect-MgGraph -Scopes 'Mail.Send' -ContextScope CurrentUser -UseDeviceAuthentication -NoWelcome
    }
    $context = Get-MgContext
    if (-not $context -or $context.Account -ne $mailbox -or $context.Scopes -notcontains 'Mail.Send') {
        throw "请运行授权邮箱，使用 $mailbox 登录并授权 Mail.Send。"
    }
    if ($Mode -eq 'send') {
        [Console]::InputEncoding = [Text.UTF8Encoding]::new($false)
        $message = [Console]::In.ReadToEnd() | ConvertFrom-Json
        $body = @{
            message = @{
                subject = $message.subject
                body = @{ contentType = 'HTML'; content = $message.html }
                toRecipients = @(@{ emailAddress = @{ address = $mailbox } })
            }
            saveToSentItems = $true
        } | ConvertTo-Json -Depth 8 -Compress
        # Once submission starts, an interrupted connection may have reached Graph.
        try {
            Invoke-MgGraphRequest -Method POST -Uri 'https://graph.microsoft.com/v1.0/me/sendMail' -ContentType 'application/json; charset=utf-8' -Body $body -ErrorAction Stop | Out-Null
        } catch {
            $status = $_.Exception.Response.StatusCode
            [Console]::Error.WriteLine($_.Exception.Message)
            if ([int]$status -in 400,401,403,404,429) { exit 1 }
            exit 3
        }
    }
    Write-Output "邮箱已连接 $mailbox"
} catch {
    [Console]::Error.WriteLine($_.Exception.Message)
    exit 1
}
