import Head from 'next/head';
import {search} from '../domain.cjs';

export function getServerSideProps({query, res}) {
  const result = search(query.category);
  res.statusCode = result.status;
  return {props: {body: result.body, category: result.status === 200 ? (query.category || '') : ''}};
}

export default function Catalog({body, category}) {
  return <main>
    <Head><title>Field catalog</title></Head>
    <h1>Field catalog</h1>
    <form action="/" method="get">
      <label>Category <select name="category" defaultValue={category}>
        <option value="">All</option><option value="paper">Paper</option>
        <option value="wood">Wood</option><option value="metal">Metal</option>
      </select></label>
      <button>Filter</button>
    </form>
    {body.error ? <p role="alert">Choose a supported category</p> :
      body.items.length === 0 ? <p role="status">No matching items</p> :
        <ul>{body.items.map(item => <li key={item.id}>{item.name}</li>)}</ul>}
  </main>;
}
