from twoaxistracking import layout, shading
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest
from shapely import affinity, geometry
import shapely


def test_shading(rectangular_geometry, active_geometry_split, square_field_layout):
    # Test shading calculation
    # Also plots the geometry (ensures no errors are raised)
    collector_geometry, min_tracker_spacing = rectangular_geometry
    X, Y, Z, tracker_distance, relative_azimuth, relative_slope = \
        square_field_layout
    shaded_fraction = shading.shaded_fraction(
        solar_elevation=3,
        solar_azimuth=120,
        total_collector_geometry=collector_geometry,
        active_collector_geometry=active_geometry_split,
        min_tracker_spacing=min_tracker_spacing,
        tracker_distance=tracker_distance,
        relative_azimuth=relative_azimuth,
        relative_slope=relative_slope,
        slope_azimuth=0,
        slope_tilt=0,
        plot=True)
    np.testing.assert_allclose(shaded_fraction, 0.190320666774)


def test_shading_zero_solar_elevation(rectangular_geometry, square_field_layout):
    # Test shading when geometries completely overlap
    collector_geometry, min_tracker_spacing = rectangular_geometry
    X, Y, Z, tracker_distance, relative_azimuth, relative_slope = \
        square_field_layout
    shaded_fraction = shading.shaded_fraction(
        solar_elevation=0,
        solar_azimuth=180,
        total_collector_geometry=collector_geometry,
        active_collector_geometry=collector_geometry,
        min_tracker_spacing=min_tracker_spacing,
        tracker_distance=tracker_distance,
        relative_azimuth=relative_azimuth,
        relative_slope=relative_slope,
        slope_azimuth=0,
        slope_tilt=0,
        plot=False)
    assert shaded_fraction == 1


def test_no_shading(rectangular_geometry, square_field_layout):
    # Test shading calculation when there is no shading (high solar elevation)
    collector_geometry, min_tracker_spacing = rectangular_geometry
    X, Y, Z, tracker_distance, relative_azimuth, relative_slope = \
        square_field_layout
    shaded_fraction = shading.shaded_fraction(
        solar_elevation=45,
        solar_azimuth=180,
        total_collector_geometry=collector_geometry,
        active_collector_geometry=collector_geometry,
        min_tracker_spacing=min_tracker_spacing,
        tracker_distance=tracker_distance,
        relative_azimuth=relative_azimuth,
        relative_slope=relative_slope,
        slope_azimuth=0,
        slope_tilt=0,
        plot=False)
    assert shaded_fraction == 0


def test_shading_below_horizon(rectangular_geometry, square_field_layout):
    # Test shading calculation when sun is below the horizon (elevation<0)
    collector_geometry, min_tracker_spacing = rectangular_geometry
    X, Y, Z, tracker_distance, relative_azimuth, relative_slope = \
        square_field_layout
    shaded_fraction = shading.shaded_fraction(
        solar_elevation=-5.1,
        solar_azimuth=180,
        total_collector_geometry=collector_geometry,
        active_collector_geometry=collector_geometry,
        min_tracker_spacing=min_tracker_spacing,
        tracker_distance=tracker_distance,
        relative_azimuth=relative_azimuth,
        relative_slope=relative_slope,
        slope_azimuth=0,
        slope_tilt=0,
        plot=False)
    assert np.isnan(shaded_fraction)


def test_shading_below_hill_horizon(rectangular_geometry, square_field_layout):
    # Test shading when sun is below horizon line caused by sloped surface
    collector_geometry, min_tracker_spacing = rectangular_geometry
    X, Y, Z, tracker_distance, relative_azimuth, relative_slope = \
        square_field_layout
    shaded_fraction = shading.shaded_fraction(
        solar_elevation=9,
        solar_azimuth=180,
        total_collector_geometry=collector_geometry,
        active_collector_geometry=collector_geometry,
        min_tracker_spacing=min_tracker_spacing,
        tracker_distance=tracker_distance,
        relative_azimuth=relative_azimuth,
        relative_slope=relative_slope,
        slope_azimuth=0,
        slope_tilt=10,
        plot=False)
    assert shaded_fraction == 1


def test_shading_max_shading_elevation(rectangular_geometry, square_field_layout):
    # Test that shaded_fraction is set to one when the solar elevation angle
    # is greater than the max_shading_elevation (even though shading may occur)
    collector_geometry, min_tracker_spacing = rectangular_geometry
    X, Y, Z, tracker_distance, relative_azimuth, relative_slope = \
        square_field_layout
    shaded_fraction = shading.shaded_fraction(
        solar_elevation=3,  # low solar elevation angle with guaranteed shading
        solar_azimuth=180,
        total_collector_geometry=collector_geometry,
        active_collector_geometry=collector_geometry,
        min_tracker_spacing=min_tracker_spacing,
        tracker_distance=tracker_distance,
        relative_azimuth=relative_azimuth,
        relative_slope=relative_slope,
        slope_azimuth=0,
        slope_tilt=10,
        max_shading_elevation=2,  # lower than true max angle for testing purposes
        plot=False)
    assert shaded_fraction == 0


def test_return_geometries_negative_solar_elevation(
        rectangular_geometry, active_geometry_split, square_field_layout):
    # Test shaded_fraction function with return_geometries=True
    # for the conditions (solar_elevation < 0)
    collector_geometry, min_tracker_spacing = rectangular_geometry
    X, Y, Z, tracker_distance, relative_azimuth, relative_slope = \
        square_field_layout
    shaded_fraction, geometries = shading.shaded_fraction(
        solar_elevation=-10,  # Solar elevation less than 0
        solar_azimuth=120,
        total_collector_geometry=collector_geometry,
        active_collector_geometry=active_geometry_split,
        min_tracker_spacing=min_tracker_spacing,
        tracker_distance=tracker_distance,
        relative_azimuth=relative_azimuth,
        relative_slope=relative_slope,
        slope_azimuth=0,
        slope_tilt=0,
        # Also plots the geometry (ensures no errors are raised)
        plot=True,
        return_geometries=True)
    assert geometries['unshaded_geometry'].equals(geometry.Polygon())
    assert geometries['shading_geometries'] == []


def test_return_geometries_below_horizon(
        rectangular_geometry, active_geometry_split, square_field_layout):
    # Test shaded_fraction function with return_geometries=True
    # for the cases when solar elevation is below horizon (sloped ground)
    collector_geometry, min_tracker_spacing = rectangular_geometry
    X, Y, Z, tracker_distance, relative_azimuth, relative_slope = \
        square_field_layout
    shaded_fraction, geometries = shading.shaded_fraction(
        solar_elevation=1,
        solar_azimuth=180,
        total_collector_geometry=collector_geometry,
        active_collector_geometry=active_geometry_split,
        min_tracker_spacing=min_tracker_spacing,
        tracker_distance=tracker_distance,
        relative_azimuth=relative_azimuth,
        relative_slope=relative_slope,
        slope_azimuth=0,
        slope_tilt=5,
        plot=False,
        return_geometries=True)
    assert geometries['unshaded_geometry'].equals(geometry.Polygon())
    assert geometries['shading_geometries'] == []


def test_return_geometries_above_max_shading_elevation(
        rectangular_geometry, active_geometry_split, square_field_layout):
    # Test shaded_fraction function with return_geometries=True
    # for the case when the solar elevation angle is greater than the
    # maximum_shading_elevation
    collector_geometry, min_tracker_spacing = rectangular_geometry
    X, Y, Z, tracker_distance, relative_azimuth, relative_slope = \
        square_field_layout
    shaded_fraction, geometries = shading.shaded_fraction(
        solar_elevation=89,
        solar_azimuth=180,
        total_collector_geometry=collector_geometry,
        active_collector_geometry=active_geometry_split,
        min_tracker_spacing=min_tracker_spacing,
        tracker_distance=tracker_distance,
        relative_azimuth=relative_azimuth,
        relative_slope=relative_slope,
        slope_azimuth=0,
        slope_tilt=0,
        max_shading_elevation=50,  # force max_shading_elevation
        plot=False,
        return_geometries=True)
    assert geometries['unshaded_geometry'].equals(active_geometry_split)
    assert geometries['shading_geometries'] == []


def test_return_geometries_normal_case(
        rectangular_geometry, active_geometry_split, square_field_layout):
    # Test shaded_fraction function with return_geometries=True
    # for the cases when there is partly overlap between shading geometries and
    # the active area
    collector_geometry, min_tracker_spacing = rectangular_geometry
    X, Y, Z, tracker_distance, relative_azimuth, relative_slope = \
        square_field_layout
    _, geometries = shading.shaded_fraction(
        solar_elevation=5.2,
        solar_azimuth=145,
        total_collector_geometry=collector_geometry,
        active_collector_geometry=active_geometry_split,
        min_tracker_spacing=min_tracker_spacing,
        tracker_distance=tracker_distance,
        relative_azimuth=relative_azimuth,
        relative_slope=relative_slope,
        slope_azimuth=0,
        slope_tilt=0,
        plot=True,
        return_geometries=True)
    expected_active_geometry = geometry.MultiPolygon([
            geometry.box(-1.9, -0.9, -0.1, -0.1),
            # The shading areas overlap the bottom right panel of the collector
            #  geometry.box(0.1, -0.9, 1.9, -0.1),
            geometry.box(-1.9, 0.1, -0.1, 0.9),
            geometry.box(0.1, 0.1, 1.9, 0.9)])
    expected_shading_geometries = shapely.affinity.translate(
        collector_geometry, 1.9646048635, -1.0098126057)
    assert geometries['unshaded_geometry'].equals(expected_active_geometry)
    assert geometries['shading_geometries'][0].equals_exact(
        expected_shading_geometries, tolerance=0.00001)
    assert len(geometries['shading_geometries']) == 1
    plt.close('all')


def test_scalar_multiple_overlapping_shaders(rectangular_geometry, active_geometry_split):
    # Verify vectorized translation and union when multiple neighbors shade
    # the reference collector simultaneously, without mutating input geometries.
    collector_geometry, min_tracker_spacing = rectangular_geometry
    original_wkt = collector_geometry.wkt
    _, _, _, tracker_distance, relative_azimuth, relative_slope = (
        layout.generate_field_layout(
            gcr=0.25,
            total_collector_area=collector_geometry.area,
            min_tracker_spacing=min_tracker_spacing,
            neighbor_order=2,
            aspect_ratio=1,
            offset=0,
            rotation=0,
        )
    )
    sf, geometries = shading.shaded_fraction(
        solar_elevation=2.0,
        solar_azimuth=135.0,
        total_collector_geometry=collector_geometry,
        active_collector_geometry=active_geometry_split,
        min_tracker_spacing=min_tracker_spacing,
        tracker_distance=tracker_distance,
        relative_azimuth=relative_azimuth,
        relative_slope=relative_slope,
        return_geometries=True,
    )
    assert collector_geometry.wkt == original_wkt
    assert isinstance(geometries['shading_geometries'], list)
    assert len(geometries['shading_geometries']) > 1

    # Compare against iterative affinity.translate + difference reference
    az_diff = 135.0 - relative_azimuth
    mask = np.cos(np.deg2rad(az_diff)) > 0
    xoff = tracker_distance[mask] * np.sin(np.deg2rad(az_diff[mask]))
    yoff = (
        -tracker_distance[mask]
        * np.cos(np.deg2rad(az_diff[mask]))
        * np.sin(np.deg2rad(2.0 - relative_slope[mask]))
        / np.cos(np.deg2rad(relative_slope[mask]))
    )
    ref_unshaded = active_geometry_split
    ref_geoms = []
    for x, y in zip(xoff, yoff):
        if np.hypot(x, y) < min_tracker_spacing:
            sg = affinity.translate(collector_geometry, x, y)
            ref_unshaded = ref_unshaded.difference(sg)
            ref_geoms.append(sg)
    ref_sf = 1 - ref_unshaded.area / active_geometry_split.area

    np.testing.assert_allclose(sf, ref_sf, atol=1e-12)
    assert geometries['unshaded_geometry'].equals(ref_unshaded)
    assert len(geometries['shading_geometries']) == len(ref_geoms)
    for got, exp in zip(geometries['shading_geometries'], ref_geoms):
        assert got.equals_exact(exp, tolerance=1e-12)


def test_vectorized_parity_with_scalar(rectangular_geometry, active_geometry_split):
    # Verify vectorized array shading matches scalar evaluation across mixed
    # regimes (night, below horizon, single shader, multi-shader, unshaded,
    # above max_shading_elevation) on a sloped dense field.
    collector_geometry, min_tracker_spacing = rectangular_geometry
    _, _, _, tracker_distance, relative_azimuth, relative_slope = (
        layout.generate_field_layout(
            gcr=0.25,
            total_collector_area=collector_geometry.area,
            min_tracker_spacing=min_tracker_spacing,
            neighbor_order=2,
            aspect_ratio=1,
            offset=0,
            rotation=15,
            slope_azimuth=180,
            slope_tilt=5,
        )
    )
    max_el = layout.max_shading_elevation(
        collector_geometry, tracker_distance, relative_slope
    )
    solar_elevation = np.array([-5.0, 0.0, 1.5, 3.0, 6.0, 12.0, 20.0, 50.0, 80.0])
    solar_azimuth = np.array([100.0, 180.0, 120.0, 135.0, 145.0, 160.0, 180.0, 180.0, 200.0])

    expected = np.array([
        shading.shaded_fraction(
            solar_elevation=float(el),
            solar_azimuth=float(az),
            total_collector_geometry=collector_geometry,
            active_collector_geometry=active_geometry_split,
            min_tracker_spacing=min_tracker_spacing,
            tracker_distance=tracker_distance,
            relative_azimuth=relative_azimuth,
            relative_slope=relative_slope,
            slope_azimuth=180,
            slope_tilt=5,
            max_shading_elevation=max_el,
        )
        for el, az in zip(solar_elevation, solar_azimuth)
    ])

    got_array = shading.shaded_fraction(
        solar_elevation=solar_elevation,
        solar_azimuth=solar_azimuth,
        total_collector_geometry=collector_geometry,
        active_collector_geometry=active_geometry_split,
        min_tracker_spacing=min_tracker_spacing,
        tracker_distance=tracker_distance.tolist(),
        relative_azimuth=relative_azimuth.tolist(),
        relative_slope=relative_slope.tolist(),
        slope_azimuth=180,
        slope_tilt=5,
        max_shading_elevation=max_el,
    )
    assert isinstance(got_array, np.ndarray)
    np.testing.assert_allclose(got_array, expected, atol=1e-12, equal_nan=True)

    idx = pd.date_range('2024-06-21 06:00', periods=len(solar_elevation), freq='h')
    got_series = shading.shaded_fraction(
        solar_elevation=pd.Series(solar_elevation, index=idx),
        solar_azimuth=pd.Series(solar_azimuth, index=idx),
        total_collector_geometry=collector_geometry,
        active_collector_geometry=active_geometry_split,
        min_tracker_spacing=min_tracker_spacing,
        tracker_distance=tracker_distance,
        relative_azimuth=relative_azimuth,
        relative_slope=relative_slope,
        slope_azimuth=180,
        slope_tilt=5,
        max_shading_elevation=max_el,
    )
    assert isinstance(got_series, pd.Series)
    pd.testing.assert_index_equal(got_series.index, idx)
    np.testing.assert_allclose(got_series.to_numpy(), expected, atol=1e-12, equal_nan=True)

    got_list = shading.shaded_fraction(
        solar_elevation=solar_elevation.tolist(),
        solar_azimuth=solar_azimuth.tolist(),
        total_collector_geometry=collector_geometry,
        active_collector_geometry=active_geometry_split,
        min_tracker_spacing=min_tracker_spacing,
        tracker_distance=tracker_distance,
        relative_azimuth=relative_azimuth,
        relative_slope=relative_slope,
        slope_azimuth=180,
        slope_tilt=5,
        max_shading_elevation=max_el,
    )
    assert isinstance(got_list, list)
    np.testing.assert_allclose(got_list, expected, atol=1e-12, equal_nan=True)


def test_vectorized_geometry_with_hole_and_circle(circular_geometry):
    # Verify vectorized coordinate translation preserves interior holes
    # and matches scalar shading on curved circular collectors.
    hole_collector = geometry.box(-2, -1, 2, 1).difference(
        geometry.box(-0.5, -0.5, 0.5, 0.5)
    )
    min_spacing_hole = layout._calculate_min_tracker_spacing(hole_collector)
    _, _, _, td, ra, rs = layout.generate_field_layout(
        gcr=0.25,
        total_collector_area=hole_collector.area,
        min_tracker_spacing=min_spacing_hole,
        neighbor_order=2,
        aspect_ratio=1,
        offset=0,
        rotation=0,
    )
    els = np.array([2.0, 5.0, 10.0])
    azs = np.array([120.0, 150.0, 180.0])
    vec_hole = shading.shaded_fraction(
        els, azs, hole_collector, hole_collector, min_spacing_hole, td, ra, rs
    )
    ref_hole = np.array([
        shading.shaded_fraction(
            float(e), float(a), hole_collector, hole_collector,
            min_spacing_hole, td, ra, rs
        )
        for e, a in zip(els, azs)
    ])
    np.testing.assert_allclose(vec_hole, ref_hole, atol=1e-12)

    circle_collector, min_spacing_circ = circular_geometry
    _, _, _, td_c, ra_c, rs_c = layout.generate_field_layout(
        gcr=0.35,
        total_collector_area=circle_collector.area,
        min_tracker_spacing=min_spacing_circ,
        neighbor_order=2,
        aspect_ratio=1,
        offset=0,
        rotation=0,
    )
    vec_circ = shading.shaded_fraction(
        els, azs, circle_collector, circle_collector,
        min_spacing_circ, td_c, ra_c, rs_c
    )
    ref_circ = np.array([
        shading.shaded_fraction(
            float(e), float(a), circle_collector, circle_collector,
            min_spacing_circ, td_c, ra_c, rs_c
        )
        for e, a in zip(els, azs)
    ])
    np.testing.assert_allclose(vec_circ, ref_circ, atol=1e-12)


def test_vectorized_edge_cases(rectangular_geometry, square_field_layout):
    collector_geometry, min_tracker_spacing = rectangular_geometry
    _, _, _, tracker_distance, relative_azimuth, relative_slope = square_field_layout

    # Empty input
    empty = shading.shaded_fraction(
        np.array([]), np.array([]), collector_geometry, collector_geometry,
        min_tracker_spacing, tracker_distance, relative_azimuth, relative_slope
    )
    assert isinstance(empty, np.ndarray)
    assert len(empty) == 0

    # All solar positions below zero or above max_shading_elevation
    none_remaining = shading.shaded_fraction(
        np.array([-5.0, 60.0]), np.array([180.0, 180.0]),
        collector_geometry, collector_geometry,
        min_tracker_spacing, tracker_distance, relative_azimuth, relative_slope,
        max_shading_elevation=30.0,
    )
    np.testing.assert_allclose(none_remaining, [np.nan, 0.0], equal_nan=True)

    # All remaining solar positions below tilted ground horizon
    all_horizon = shading.shaded_fraction(
        np.array([2.0, 5.0]), np.array([180.0, 180.0]),
        collector_geometry, collector_geometry,
        min_tracker_spacing, tracker_distance, relative_azimuth, relative_slope,
        slope_azimuth=0, slope_tilt=10,
    )
    np.testing.assert_allclose(all_horizon, [1.0, 1.0])

    # No neighbors in +/-90 deg field of view
    no_neighbors_in_view = shading.shaded_fraction(
        np.array([5.0]), np.array([180.0]),
        collector_geometry, collector_geometry,
        min_tracker_spacing, np.array([8.0]), np.array([0.0]), np.array([0.0]),
    )
    np.testing.assert_allclose(no_neighbors_in_view, [0.0])

    # Neighbors in field of view, but none within shading distance/bounding box
    no_hits = shading.shaded_fraction(
        np.array([45.0, 50.0]), np.array([180.0, 180.0]),
        collector_geometry, collector_geometry,
        min_tracker_spacing, tracker_distance, relative_azimuth, relative_slope,
    )
    np.testing.assert_allclose(no_hits, [0.0, 0.0])

    # Every hit timestep has at most a single shading collector
    single_hit = shading.shaded_fraction(
        np.array([5.2]), np.array([145.0]),
        collector_geometry, collector_geometry,
        min_tracker_spacing, tracker_distance, relative_azimuth, relative_slope,
    )
    single_hit_scalar = shading.shaded_fraction(
        5.2, 145.0,
        collector_geometry, collector_geometry,
        min_tracker_spacing, tracker_distance, relative_azimuth, relative_slope,
    )
    np.testing.assert_allclose(single_hit, [single_hit_scalar], atol=1e-12)

    # Array input with plot=True delegates per timestep
    plotted = shading.shaded_fraction(
        [3.0, 45.0], [120.0, 180.0],
        collector_geometry, collector_geometry,
        min_tracker_spacing, tracker_distance, relative_azimuth, relative_slope,
        plot=True,
    )
    assert isinstance(plotted, list)
    assert len(plotted) == 2
    assert plotted[1] == 0.0
    plt.close('all')

    # Array input with return_geometries=True raises ValueError
    with pytest.raises(ValueError, match="only supported for scalar"):
        shading.shaded_fraction(
            [3.0, 5.0], [120.0, 145.0],
            collector_geometry, collector_geometry,
            min_tracker_spacing, tracker_distance, relative_azimuth, relative_slope,
            return_geometries=True,
        )
