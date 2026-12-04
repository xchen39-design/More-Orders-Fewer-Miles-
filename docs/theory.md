# Model properties and proof sketches

These are properties of the specified model, not new graph theory theorems.
All distances below are shortest travel times on the fixed synthetic road graph.

## T1. Expected average degree and density

Let orders have IID locations drawn with replacement from the fixed pool. Let
X_ij be the indicator that orders i and j are compatible, and let p=E[X_ij].
The fixed rule and map make p the same for every pair. By linearity of
expectation, E[|E|]=sum_(i<j) E[X_ij]=n(n-1)p/2. The handshaking lemma gives
average degree=2|E|/n, hence E[average degree]=(n-1)p. Expected edge density is
E[2|E|/(n(n-1))]=p. No independence between different edge indicators is
needed: pairs sharing an order may be dependent. Increased demand increases
the expected number of available partners, not necessarily edge density.
Duplicate locations still have distinct order IDs and are included in p.

## T2. Pair batching: trip-count and cost objectives differ

At limit two, a partition consists of disjoint compatible pairs (a matching M)
and n-2|M| singletons. The trip count is |M|+n-2|M|=n-|M|. Minimizing it gives
n-nu(G_C), where nu is maximum matching cardinality. This is not necessarily
the minimum of the combined travel-and-delay objective.

For the combined objective, start from Q0=sum_i q_i, where q_i=2d(r,v_i).
Replacing singleton trips i,j by their optimal feasible pair trip changes
the objective by q_ij-q_i-q_j=-s_ij. For any pair partition represented by M,
Q(M)=Q0-sum_(ij in M) s_ij. Thus minimizing Q is equivalent to a
maximum-weight matching with weights s_ij. Negative savings can be excluded
and zero savings omitted without changing optimal objective value; unmatched
orders remain singletons. Maximizing cardinality first can choose a worse Q.

## T3. A feasible batch induces a compatibility clique

Take a feasible route and retain any subset of its stops in their original
order. Replace the removed sections by shortest paths. The triangle
inequality ensures arrival at every retained stop is no later than before.
Its direct-delivery baseline is unchanged, so its extra delay cannot
increase. In particular, every retained pair has a feasible order; all pairs
in the batch are adjacent in G_C. Therefore the batch induces a clique.

The converse is false. Consider a star with three customer leaves, each
5 travel minutes from the depot, and delta=10. Any pair has arrivals (5,15)
and delays (0,10), so G_C contains K3. Any triple has arrivals (5,15,25),
and delays (0,10,20); the last delay violates delta. A clique must therefore
be checked by route enumeration. The automated star fixture verifies this.

## T4. Objective monotonicity

Every partition permitted at limit k is still permitted at limit k+1.
Minimizing the same objective over nested feasible sets gives
J1* >= J2* >= J3* >= J4*. Singleton feasibility ensures these optima exist.
This guarantees neither diminishing marginal improvements nor separate
monotonicity of travel C or extra delay D. Empirical component values are
those of the selected optimum; tied partitions need not have identical C,D.

## Why prefix caching is valid

Compatibility, feasibility, and optimal route cost for a batch depend only
on its order locations and the fixed map, delta and lambda. They do not
depend on orders outside the batch. Thus filtering n=40 candidates to IDs
less than n, and sizes no greater than k, produces the same candidate set
as fresh construction on that prefix. Independent small-instance tests
compare both constructions, including routes and costs.

## Exact optimization and numerical certification

Every batch of size at most four is evaluated over all permutations.
Each feasible partition has an additive objective and each batch's best
route is independent of other batches, because all batches leave at time
zero and there is no fleet constraint. Using the minimum-cost route for
each batch therefore preserves the global optimum. The set-partitioning
constraints cover every order exactly once. For k>=3, only HiGHS status 0
with reported MIP relative gap at most 1e-10 is labeled solver-certified optimal,
within the solver's numerical tolerances. A timeout incumbent is explicitly
uncertified. Singletons are analytical; k=2 uses exact weighted matching
(floating arithmetic). Both the ILP and matching are checked against
independent exhaustive partition enumeration on small instances.
