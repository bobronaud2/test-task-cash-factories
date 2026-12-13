import assert from 'node:assert/strict';
import { test } from 'node:test';
import { loadWorkspace as retail } from '../../apps/retail/frontend/src/api.ts';
import { loadWorkspace as quizzes } from '../../apps/quizzes/frontend/src/api.ts';
import { loadWorkspace as animals } from '../../apps/animals/frontend/src/api.ts';
import { startSession as companion } from '../../apps/companion/frontend/src/api.ts';

for (const [name, load] of Object.entries({
  retail,
  quizzes,
  animals,
  companion,
})) {
  test(`${name}: concurrent bootstrap uses one session, later visits reload data`, async (t) => {
    let requests = 0;
    let release;
    const gate = new Promise((resolve) => {
      release = resolve;
    });
    t.mock.method(globalThis, 'fetch', async () => {
      const session = ++requests;
      await gate;
      return Response.json({ session });
    });

    const first = load();
    const second = load();
    release();
    const results = await Promise.all([first, second]);
    assert.equal(
      requests,
      1,
      'Parallel startup must not create two cookie sessions',
    );
    assert.deepEqual(results, [{ session: 1 }, { session: 1 }]);
    assert.deepEqual(
      await load(),
      { session: 2 },
      'A later visit must receive fresh state',
    );
  });

  test(`${name}: failed bootstrap can be retried`, async (t) => {
    let requests = 0;
    t.mock.method(globalThis, 'fetch', async () => {
      if (++requests === 1) throw new TypeError('Connection lost');
      return Response.json({ session: 'recovered' });
    });
    const results = await Promise.allSettled([load(), load()]);
    assert.equal(requests, 1);
    assert.ok(results.every((result) => result.status === 'rejected'));
    assert.deepEqual(await load(), { session: 'recovered' });
    assert.equal(requests, 2);
  });
}
