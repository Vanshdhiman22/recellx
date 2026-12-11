const webpush = require('web-push');
let input = '';
process.stdin.setEncoding('utf8').on('data', chunk => input += chunk).on('end', async () => {
  try {
    const {subscription, payload} = JSON.parse(input);
    const result = await webpush.sendNotification(subscription, JSON.stringify(payload), {
      TTL: 900, timeout: 12000,
      vapidDetails: {subject:process.env.ALERT_VAPID_SUBJECT,publicKey:process.env.ALERT_VAPID_PUBLIC,privateKey:process.env.ALERT_VAPID_PRIVATE}
    });
    console.log(JSON.stringify({status:result.statusCode}));
  } catch (error) {
    console.log(JSON.stringify({status:error.statusCode || 0}));
  }
});
