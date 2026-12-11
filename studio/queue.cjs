// Optional Redis/BullMQ scheduler. The SQL outbox remains the durable source of truth.
const {Queue,Worker}=require('bullmq');
const {execFile}=require('node:child_process');
const {promisify}=require('node:util');
const path=require('node:path');
const url=new URL(process.env.REDIS_URL);
if(!['redis:','rediss:'].includes(url.protocol))throw Error('Invalid Redis protocol');
const connection={host:url.hostname,port:Number(url.port||6379),username:decodeURIComponent(url.username||''),password:decodeURIComponent(url.password||''),db:Number(url.pathname.slice(1)||0),...(url.protocol==='rediss:'?{tls:{}}:{})};
async function main(){
 const queue=new Queue('aperture-stock',{connection});
 await queue.upsertJobScheduler('drain-outbox',{every:5000},{name:'drain',opts:{attempts:3,backoff:{type:'exponential',delay:1000},removeOnComplete:20,removeOnFail:100}});
 const worker=new Worker(queue.name,async()=>{await promisify(execFile)(process.env.PYTHON_EXECUTABLE||'python',['manage.py','stockworker','--once'],{cwd:path.resolve(__dirname,'..'),timeout:600000})},{connection,concurrency:1});
 worker.on('failed',()=>console.error('Stock queue batch failed; inspect worker and database health.'));
 async function stop(){await worker.close();await queue.close();process.exit(0)}
 process.on('SIGINT',stop);process.on('SIGTERM',stop)
}
main().catch(()=>{console.error('Could not start the Redis stock scheduler.');process.exitCode=1});
