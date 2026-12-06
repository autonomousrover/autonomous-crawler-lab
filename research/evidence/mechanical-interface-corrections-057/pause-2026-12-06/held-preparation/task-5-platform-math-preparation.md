# Task 5 synthetic platform math preparation

This is a local handoff for the approved preparation brief. Both Python files remain untracked. The fixtures use invented inputs. No study configuration, frozen input, registry, workflow, or reviewed helper was edited.

## API and assumptions

- `grade_drive_demands(*, mass_kg, grade_rad, rolling_coefficient, uphill_acceleration_m_s2, gravity_m_s2=9.80665)` returns normal load, separate grade, rolling and inertial forces, signed uphill traction demand in N, and its magnitude divided by normal load. Motion is along +tangent and gravity defaults to the physical standard-gravity constant in m/s². Grade arithmetic rejects overflow and nonzero results that round to zero.
- `traction_torque_limits(*, required_force_n, normal_load_n, friction_coefficient, wheel_radii_m, radius_unit, motoring_torque_limits_nm, braking_torque_limits_nm)` returns each force capacity, the minimum friction/directional torque capacity, and its margin over demand magnitude, all in N. The pass includes equality. Negative demand uses braking limits. The explicit radius declaration must be `"m"`. The caller vouches for numeric inputs and supplied at-wheel limit assumptions.
- `vertical_spring_group(applied, *, support_points_mm, spring_rate_n_per_mm, preload_n, compression_travel_mm, extension_travel_mm)` operates in local support plane axes with shared support z and upward positive z. Travel inputs accept one nonnegative value or one per support. Array outputs follow support order. It preserves baseline preload and reports signed total reactions, incremental deflections (compression positive), per-point lift, bottom and droop flags, and the combined contact/travel verdict. Residuals reconstruct Fz, Mx and My about the centroid. The returned horizontal force and yaw are applied demands outside the normal solve. The static small-displacement model uses independent equal springs on a rigid plane. Its linear extrapolation stays visible when an individual limit is exceeded. The reused bolt solver's full-constraint rank tolerance applies.

For the symmetric rectangular fixture with centered coordinates x and y, each reaction is `R/4 + My_applied*x/sum(x_i²) - Mx_applied*y/sum(y_i²)`. The eccentric fixture checks that expression independently, then sums vertical forces and moments about the global datum. Distinct preload controls check both a self-stress pattern and a baseline with a nonzero normal moment. Other controls cover stiffness scaling, lift, bottom, droop, degenerate supports, directional torque and friction limits, radius declarations, and invalid or unrepresentable inputs.

The module has no post-slip, unilateral-contact, post-bottoming, damper or dynamics solve. Its limits are caller assumptions, and no physical rating, operating envelope, or qualification follows from these controls.

## Test evidence

Run from the isolated lab worktree with Python 3.11.

```sh
/private/tmp/electrical-audit-venv/bin/python -B -m unittest discover -s tests -p test_mechanical_r2_platform_math.py
```

- Initial RED exited 1 with `ImportError: cannot import name 'mechanical_r2_platform_math' from 'experiments'`, before the module existed.
- Initial GREEN exited 0 with `Ran 13 tests in 0.003s` and `OK`.
- Grade underflow RED exited 1 with `Ran 13 tests in 0.003s` and `FAILED (failures=2)`. The two subtests each raised `AssertionError: ValueError not raised`, for underflow of inertial force and of required friction.
- Final GREEN exited 0 with `Ran 13 tests in 0.003s` and `OK`.

```sh
/private/tmp/electrical-audit-venv/bin/python -B -m unittest discover -s tests -p test_mechanical_r2_load_math.py
```

Reviewed helper controls exited 0 with `Ran 24 tests in 0.003s` and `OK`.

```sh
shasum -a 256 experiments/mechanical_r2_platform_math.py tests/test_mechanical_r2_platform_math.py experiments/mechanical_r2_load_math.py
```

```text
7ed9d72797804182d6bd2581ce0c86c803d0c8e46f38a630cd91ef2f74226954  experiments/mechanical_r2_platform_math.py
19aa97360aaee6ae76ada73ff988ec814001405ce059e276c92f87b1f1636ca9  tests/test_mechanical_r2_platform_math.py
af83005a26bd0d3d4258fc3aea7b61142596ca604a2dc1600db242743fefa94e  experiments/mechanical_r2_load_math.py
```

## Revision after independent review

The spring verdict now uses a comparison band of sixteen relative machine epsilons at the scale of the largest returned reaction or deflection, with no absolute floor. The allowance covers floating-point roundoff from centering and the scaled solve near equality. It leaves reactions, deflections and residuals unchanged, and does not guarantee that an ill-conditioned solve will pass. The synthetic comparison includes the exact triangular boundary and a resolvable excursion beyond it. The rank limit in the reviewed solver continues to apply.

The verdict also requires normal equilibrium. Each nonzero applied component uses its own magnitude to set the residual tolerance, independent of preload and the other components. Exactly zero applied components use the summed roundoff scales of their reconstructed reaction terms, with moment terms expressed in their own lever units. This fails closed for loss of a small applied force or couple under a huge preload and for a subnormal force lost while being distributed. Explicitly computed wheel capacities and spring travel reject nonzero inputs that would yield zero through underflow. The outer support collection uses contextual validation.

### Review regression RED

```sh
/private/tmp/electrical-audit-venv/bin/python -B -m unittest discover -s tests -p test_mechanical_r2_platform_math.py
```

Exit 1, with the following output.

```text
...FFF.......FE.F.FF
======================================================================
ERROR: test_invalid_spring_data_or_nonrepresentable_outputs (test_mechanical_r2_platform_math.SpringGroup.test_invalid_spring_data_or_nonrepresentable_outputs) (changes={'support_points_mm': None})
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/Users/patrick/.codex/worktrees/mechanical-r2-lab/tests/test_mechanical_r2_platform_math.py", line 213, in test_invalid_spring_data_or_nonrepresentable_outputs
    self.springs(load, **changes)
  File "/Users/patrick/.codex/worktrees/mechanical-r2-lab/tests/test_mechanical_r2_platform_math.py", line 106, in springs
    return platform.vertical_spring_group(force, **(valid | changes))
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/Users/patrick/.codex/worktrees/mechanical-r2-lab/experiments/mechanical_r2_platform_math.py", line 171, in vertical_spring_group
    points = tuple(_numbers(point, "support point_mm", _finite) for point in support_points_mm)
                  ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
TypeError: 'NoneType' object is not iterable

======================================================================
FAIL: test_nonzero_capacity_cannot_underflow_to_zero (test_mechanical_r2_platform_math.DriveLimits.test_nonzero_capacity_cannot_underflow_to_zero) (changes={'normal_load_n': 1e-100, 'friction_coefficient': 1e-300})
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/Users/patrick/.codex/worktrees/mechanical-r2-lab/tests/test_mechanical_r2_platform_math.py", line 87, in test_nonzero_capacity_cannot_underflow_to_zero
    with self.subTest(changes=changes), self.assertRaisesRegex(ValueError, "underflows"):
AssertionError: ValueError not raised

======================================================================
FAIL: test_nonzero_capacity_cannot_underflow_to_zero (test_mechanical_r2_platform_math.DriveLimits.test_nonzero_capacity_cannot_underflow_to_zero) (changes={'wheel_radii_m': (1e+300, 0.5), 'motoring_torque_limits_nm': (1e-100, 0)})
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/Users/patrick/.codex/worktrees/mechanical-r2-lab/tests/test_mechanical_r2_platform_math.py", line 87, in test_nonzero_capacity_cannot_underflow_to_zero
    with self.subTest(changes=changes), self.assertRaisesRegex(ValueError, "underflows"):
AssertionError: ValueError not raised

======================================================================
FAIL: test_nonzero_capacity_cannot_underflow_to_zero (test_mechanical_r2_platform_math.DriveLimits.test_nonzero_capacity_cannot_underflow_to_zero) (changes={'wheel_radii_m': (1e+300, 0.5), 'braking_torque_limits_nm': (1e-100, 0)})
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/Users/patrick/.codex/worktrees/mechanical-r2-lab/tests/test_mechanical_r2_platform_math.py", line 87, in test_nonzero_capacity_cannot_underflow_to_zero
    with self.subTest(changes=changes), self.assertRaisesRegex(ValueError, "underflows"):
AssertionError: ValueError not raised

======================================================================
FAIL: test_exact_contact_and_travel_boundary_with_solver_roundoff (test_mechanical_r2_platform_math.SpringGroup.test_exact_contact_and_travel_boundary_with_solver_roundoff)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/Users/patrick/.codex/worktrees/mechanical-r2-lab/tests/test_mechanical_r2_platform_math.py", line 170, in test_exact_contact_and_travel_boundary_with_solver_roundoff
    self.assertTrue(boundary.passes)
AssertionError: False is not true

======================================================================
FAIL: test_nonzero_deflection_cannot_underflow_to_zero (test_mechanical_r2_platform_math.SpringGroup.test_nonzero_deflection_cannot_underflow_to_zero)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/Users/patrick/.codex/worktrees/mechanical-r2-lab/tests/test_mechanical_r2_platform_math.py", line 193, in test_nonzero_deflection_cannot_underflow_to_zero
    with self.assertRaisesRegex(ValueError, "deflection_mm underflows"):
AssertionError: ValueError not raised

======================================================================
FAIL: test_unresolved_equilibrium_fails_closed_after_preload_cancellation (test_mechanical_r2_platform_math.SpringGroup.test_unresolved_equilibrium_fails_closed_after_preload_cancellation)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/Users/patrick/.codex/worktrees/mechanical-r2-lab/tests/test_mechanical_r2_platform_math.py", line 186, in test_unresolved_equilibrium_fails_closed_after_preload_cancellation
    self.assertFalse(force.passes)
AssertionError: True is not false

======================================================================
FAIL: test_unresolved_tiny_force_divided_across_supports_fails_closed (test_mechanical_r2_platform_math.SpringGroup.test_unresolved_tiny_force_divided_across_supports_fails_closed)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/Users/patrick/.codex/worktrees/mechanical-r2-lab/tests/test_mechanical_r2_platform_math.py", line 201, in test_unresolved_tiny_force_divided_across_supports_fails_closed
    self.assertFalse(result.passes)
AssertionError: True is not false

----------------------------------------------------------------------
Ran 18 tests in 0.004s

FAILED (failures=7, errors=1)
```

An intermediate run still failed the two wheel-division message assertions because the sum helper caught and relabeled the division's underflow error. The sum helper now wraps only arithmetic overflow, preserving the diagnostic from the checked division.

### Review regression GREEN

```sh
/private/tmp/electrical-audit-venv/bin/python -B -m unittest discover -s tests -p test_mechanical_r2_platform_math.py
```

Exit 0.

```text
..................
----------------------------------------------------------------------
Ran 18 tests in 0.004s

OK
```

```sh
/private/tmp/electrical-audit-venv/bin/python -B -m unittest discover -s tests -p test_mechanical_r2_load_math.py
```

Exit 0.

```text
........................
----------------------------------------------------------------------
Ran 24 tests in 0.003s

OK
```

```sh
shasum -a 256 experiments/mechanical_r2_platform_math.py tests/test_mechanical_r2_platform_math.py experiments/mechanical_r2_load_math.py
PATH=/Library/Developer/CommandLineTools/usr/bin:$PATH git status --short -- experiments/mechanical_r2_platform_math.py tests/test_mechanical_r2_platform_math.py
```

Both commands exited 0.

```text
7b914bf736f90d682162e2c3a5ed86facc9af95a7e13dd576de8fec443963efe  experiments/mechanical_r2_platform_math.py
01ae8f698fb311f87a93600b661adbc883fb87aa865620fae1055ffba46f6a41  tests/test_mechanical_r2_platform_math.py
af83005a26bd0d3d4258fc3aea7b61142596ca604a2dc1600db242743fefa94e  experiments/mechanical_r2_load_math.py
?? experiments/mechanical_r2_platform_math.py
?? tests/test_mechanical_r2_platform_math.py
```

## Second revision after re-review

Nearly symmetric reactions can cancel in a given moment component while accurately resolving a small applied couple. Each residual now uses the greater of its applied component's roundoff scale and the summed roundoff scale of the corresponding reaction terms. An inexact residual still fails closed when a nonzero applied component lies inside that roundoff band. A separate synthetic control loses a small applied couple in the presence of large reaction terms. An in-memory mutation without the resolution check reproduces a false passing verdict for this control. The contact and travel flag rules and raw outputs are unchanged in this revision.

### Mixed-load regression RED and GREEN

```sh
/private/tmp/electrical-audit-venv/bin/python -B -m unittest discover -s tests -p test_mechanical_r2_platform_math.py
```

Before the second revision, exit 1.

```text
.................FF..
======================================================================
FAIL: test_small_applied_couple_balances_with_reaction_moment_cancellation (test_mechanical_r2_platform_math.SpringGroup.test_small_applied_couple_balances_with_reaction_moment_cancellation) (moment=0.01)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/Users/patrick/.codex/worktrees/mechanical-r2-lab/tests/test_mechanical_r2_platform_math.py", line 190, in test_small_applied_couple_balances_with_reaction_moment_cancellation
    self.assertTrue(result.passes)
AssertionError: False is not true

======================================================================
FAIL: test_small_applied_couple_balances_with_reaction_moment_cancellation (test_mechanical_r2_platform_math.SpringGroup.test_small_applied_couple_balances_with_reaction_moment_cancellation) (moment=0.1)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/Users/patrick/.codex/worktrees/mechanical-r2-lab/tests/test_mechanical_r2_platform_math.py", line 190, in test_small_applied_couple_balances_with_reaction_moment_cancellation
    self.assertTrue(result.passes)
AssertionError: False is not true

----------------------------------------------------------------------
Ran 20 tests in 0.005s

FAILED (failures=2)
```

After the second revision, exit 0.

```text
....................
----------------------------------------------------------------------
Ran 20 tests in 0.005s

OK
```

### Independent resolution guard control

```sh
/private/tmp/electrical-audit-venv/bin/python -B -c 'from experiments import mechanical_r2_platform_math as platform
import sys
import unittest

platform._balanced = lambda residual, target, reaction_roundoff: abs(residual) <= max(
    platform._roundoff(target), reaction_roundoff
)
sys.path.insert(0, "tests")
suite = unittest.defaultTestLoader.loadTestsFromName(
    "test_mechanical_r2_platform_math.SpringGroup.test_lost_applied_couple_cannot_pass_with_large_reaction_terms"
)
sys.exit(not unittest.TextTestRunner().run(suite).wasSuccessful())'
```

The deliberately weakened check exited 1.

```text
F
======================================================================
FAIL: test_lost_applied_couple_cannot_pass_with_large_reaction_terms (test_mechanical_r2_platform_math.SpringGroup.test_lost_applied_couple_cannot_pass_with_large_reaction_terms)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/Users/patrick/.codex/worktrees/mechanical-r2-lab/tests/test_mechanical_r2_platform_math.py", line 198, in test_lost_applied_couple_cannot_pass_with_large_reaction_terms
    self.assertFalse(result.passes)
AssertionError: True is not false

----------------------------------------------------------------------
Ran 1 test in 0.000s

FAILED (failures=1)
```

### Reviewed helper and final files

```sh
/private/tmp/electrical-audit-venv/bin/python -B -m unittest discover -s tests -p test_mechanical_r2_load_math.py
```

Exit 0.

```text
........................
----------------------------------------------------------------------
Ran 24 tests in 0.003s

OK
```

```sh
shasum -a 256 experiments/mechanical_r2_platform_math.py tests/test_mechanical_r2_platform_math.py experiments/mechanical_r2_load_math.py
PATH=/Library/Developer/CommandLineTools/usr/bin:$PATH git status --short -- experiments/mechanical_r2_platform_math.py tests/test_mechanical_r2_platform_math.py
```

Both commands exited 0.

```text
4c009e0cf56d23a5cb74f6c3fe1bdc3a25a7ea826f3825789837b78806373aae  experiments/mechanical_r2_platform_math.py
51a9b37c3510fdb13ed24bfae9dccbca6daffc415bfd65fb3f119130e1607d31  tests/test_mechanical_r2_platform_math.py
af83005a26bd0d3d4258fc3aea7b61142596ca604a2dc1600db242743fefa94e  experiments/mechanical_r2_load_math.py
?? experiments/mechanical_r2_platform_math.py
?? tests/test_mechanical_r2_platform_math.py
```
