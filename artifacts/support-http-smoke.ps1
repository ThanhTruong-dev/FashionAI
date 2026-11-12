$ErrorActionPreference = 'Stop'
$supportBase = 'http://localhost:5093/api/v1'
$supportTag = [guid]::NewGuid().ToString('N')
$supportEmail = "support-http-$supportTag@example.invalid"
$supportPassword = 'HttpCheck@' + $supportTag
$fixtureId = 0
$adminSessionId = $null
$adminId = 0
function Invoke-SupportApi($path, $body, $token, $method = 'POST') {
    $headers = @{}
    if ($token) { $headers.Authorization = "Bearer $token" }
    if ($method -eq 'GET') { return (Invoke-RestMethod "$supportBase/$path" -Headers $headers -Method Get -TimeoutSec 30).data }
    return (Invoke-RestMethod "$supportBase/$path" -Headers $headers -Method $method -ContentType 'application/json' -Body ($body | ConvertTo-Json -Depth 6) -TimeoutSec 30).data
}
try {
    Invoke-SupportApi 'auth/register' @{displayName='HTTP support check';username="http_$supportTag";email=$supportEmail;password=$supportPassword;confirmPassword=$supportPassword;role='customer';acceptTerms=$true} $null | Out-Null
    $shopper = Invoke-SupportApi 'auth/login' @{email=$supportEmail;password=$supportPassword} $null
    $fixtureId = [int]$shopper.accountId
    $admin = Invoke-SupportApi 'auth/login' @{email='admin@fashionai.example';password='Admin@1234'} $null
    $adminId = [int]$admin.accountId
    $jwtSegment = $admin.accessToken.Split('.')[1].Replace('-','+').Replace('_','/')
    $jwtSegment = $jwtSegment.PadRight($jwtSegment.Length + ((4 - $jwtSegment.Length % 4) % 4), '=')
    $jwtPayload = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($jwtSegment))
    $adminSessionId = [regex]::Match($jwtPayload, '"SessionId":"([^"]+)"').Groups[1].Value
    if ($admin.role -ne 'Admin') { throw 'Demo login did not return Admin role.' }
    $contract = Invoke-SupportApi 'users/me/merchant-registration/contract' $null $shopper.accessToken 'GET'
    $merchant = Invoke-SupportApi 'users/me/merchant-registration' @{shopName='HTTP support fixture';legalName='HTTP representative';contactPhone='0901234567';contractVersion=$contract.version;acceptContract=$true} $shopper.accessToken
    if ($merchant.role -ne 'Merchant') { throw 'Enrollment did not return Merchant role.' }
    $profile = Invoke-SupportApi 'users/me' $null $merchant.accessToken 'GET'
    if ($profile.email -ne $supportEmail) { throw 'Merchant lost access to user profile.' }
    $ticket = Invoke-SupportApi 'merchant-support' @{subject='HTTP check product issue';category='products';content='HTTP support test content'} $merchant.accessToken
    $alerts = Invoke-SupportApi 'merchant-support/notifications' $null $admin.accessToken 'GET'
    if (!($alerts.items | Where-Object id -eq $ticket.id)) { throw 'Admin notification not present.' }
    Invoke-SupportApi "merchant-support/$($ticket.id)/messages" @{content='HTTP Admin reply'} $admin.accessToken | Out-Null
    $conversation = Invoke-SupportApi "merchant-support/$($ticket.id)" $null $merchant.accessToken 'GET'
    if ($conversation.messages.Count -ne 2 -or $conversation.messages[-1].senderRole -ne 'Admin') { throw 'HTTP conversation did not preserve reply.' }
    $incoming = Invoke-SupportApi 'merchant-support/notifications' $null $merchant.accessToken 'GET'
    if ($incoming.unreadCount -ne 1) { throw 'Merchant notification missing.' }
    Invoke-SupportApi "merchant-support/$($ticket.id)/read" @{lastReadMessageId=$conversation.messages[-1].id} $merchant.accessToken | Out-Null
    $incoming = Invoke-SupportApi 'merchant-support/notifications' $null $merchant.accessToken 'GET'
    if ($incoming.unreadCount -ne 0) { throw 'Read marker did not clear notification.' }
    Write-Output 'PASS: HTTP demo Admin login, contract enrollment, user profile access, ticket creation, Admin notification/reply, merchant notification and read marker.'
} finally {
    $cleanup = [System.Data.SqlClient.SqlConnection]::new($env:ConnectionStrings__DefaultConnection)
    try {
        $cleanup.Open()
        $command = $cleanup.CreateCommand()
        $command.CommandText = @'
BEGIN TRANSACTION;
DECLARE @fixture int = (SELECT id FROM dbo.users WHERE id=@id AND email=@email);
DELETE r FROM dbo.MerchantSupportReads r JOIN dbo.MerchantSupportTickets t ON r.ticket_id=t.id JOIN dbo.merchants m ON t.merchant_id=m.id WHERE m.owner_user_id=@fixture;
DELETE x FROM dbo.MerchantSupportMessages x JOIN dbo.MerchantSupportTickets t ON x.ticket_id=t.id JOIN dbo.merchants m ON t.merchant_id=m.id WHERE m.owner_user_id=@fixture;
DELETE t FROM dbo.MerchantSupportTickets t JOIN dbo.merchants m ON t.merchant_id=m.id WHERE m.owner_user_id=@fixture;
DELETE FROM dbo.MerchantAgreements WHERE user_id=@fixture;
DELETE FROM dbo.user_sessions WHERE user_id=@fixture;
DELETE FROM dbo.user_roles WHERE user_id=@fixture;
DELETE FROM dbo.merchants WHERE owner_user_id=@fixture;
DELETE FROM dbo.user_profiles WHERE user_id=@fixture;
DELETE FROM dbo.users WHERE id=@fixture;
DELETE FROM dbo.user_sessions WHERE user_id=@admin AND session_id=@session;
COMMIT;
'@
        $command.Parameters.AddWithValue('@id', $fixtureId) | Out-Null
        $command.Parameters.AddWithValue('@email', $supportEmail) | Out-Null
        $command.Parameters.AddWithValue('@admin', $adminId) | Out-Null
        $sessionValue = if ($adminSessionId) { [guid]$adminSessionId } else { [guid]::Empty }
        $command.Parameters.AddWithValue('@session', $sessionValue) | Out-Null
        $command.ExecuteNonQuery() | Out-Null
        Write-Output 'HTTP fixture and its test sessions removed.'
    } finally { $cleanup.Dispose() }
}
