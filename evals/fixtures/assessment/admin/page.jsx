export async function getServerSideProps({req}) {
  const session = await loadSession(req);
  if (!session) return {redirect: {destination: '/login', permanent: false}};
  if (session.role !== 'editor') return {notFound: true};
  return {props: {item: await loadItem(session)}};
}
export default function Edit({item}) {
  const {saving, error, submit} = useItemEditor(item);
  return <form onSubmit={submit}><label>Name<input name="name" defaultValue={item.name}/></label>
    <button disabled={saving}>Save</button>{error && <div role="alert">{error}</div>}</form>;
}
