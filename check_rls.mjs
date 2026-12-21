// Disposable PostgreSQL with a mock Auth schema. Never connects to a server.
import {readFileSync} from 'node:fs'
import {pathToFileURL} from 'node:url'
import assert from 'node:assert/strict'
const {PGlite}=await import(process.env.PGLITE_MODULE ? pathToFileURL(process.env.PGLITE_MODULE).href : '@electric-sql/pglite')
const db=new PGlite()
const a='aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa', b='bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb'
await db.exec(`create role anon; create role authenticated; create schema auth;
create table auth.users(id uuid primary key); insert into auth.users values ('${a}'),('${b}');
create function auth.uid() returns uuid language sql as $$ select current_setting('request.jwt.claim.sub',true)::uuid $$;
grant usage on schema auth to authenticated;`)
for(const f of ['schema.sql','vocabulary.sql','v3_memory.sql','supabase/migrations/20261221153223_engbnb_cloud.sql'])
 await db.exec(readFileSync(f,'utf8'))
const asUser=id=>db.exec(`reset role; set role authenticated; set request.jwt.claim.sub='${id}'`)
const scalar=async q=>Object.values((await db.query(q)).rows[0])[0]
for(const table of ['eng_events','vocab_events']){
 await db.exec('reset role; set role anon')
 await assert.rejects(db.query('select * from '+table),{code:'42501'})
 await asUser(a)
 await db.exec(`insert into ${table}(id,payload) values ('x','{"kind":"영작 분석"}')`)
 await asUser(b)
 assert.equal(await scalar('select count(*) from '+table),0)
 for(const q of [`insert into ${table} values ('${a}','y',now(),'{}')`,`delete from ${table}`,`update ${table} set payload='{}'`])
  await assert.rejects(db.query(q),{code:'42501'})
 await db.exec(`insert into ${table}(id,payload) values ('x','{}')`)
}
await assert.rejects(db.query("select public.forget_writing('x')"),/Unknown memory/)
for(let n=1;n<=51;n++)assert.equal(await scalar('select eng_reserve_call()'),n%51)
await asUser(a)
assert.equal(await scalar('select count(*) from eng_usage'),0)
await db.exec("select public.forget_writing('x')")
assert.equal(await scalar("select count(*) from eng_events"),0)
await asUser(b)
assert.equal(await scalar('select eng_remove_me()'),true)
await db.exec('reset role')
for(const t of ['eng_usage','eng_events'])assert.equal(await scalar('select count(*) from '+t),0)
assert.equal(await scalar('select owner from vocab_events'),a)
await db.close()
console.log('PASS PostgreSQL RLS, quotas, memory and account deletion')
