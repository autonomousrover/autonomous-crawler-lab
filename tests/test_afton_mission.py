"""Georeferencing and viewpoint invariants for the Afton mission."""
import unittest
import numpy as np
from experiments.afton_mission import ordered_interval, sample_dem, ground_frame, resample_route, make_trajectory

class AftonMissionTests(unittest.TestCase):
    def test_interval_uses_image_identity_and_capture_order_not_map_center(self):
        rows=[{'id':str(i),'captured_at':1000*i,'geometry':{'coordinates':[-92+i*.0001,44]}} for i in [3,1,4,2]]
        chosen=ordered_interval(rows,'1','3')
        self.assertEqual([x['id'] for x in chosen],['1','2','3'])
        with self.assertRaises(ValueError): ordered_interval(rows,'missing','3')
        with self.assertRaises(ValueError): ordered_interval(rows+[rows[0]],'1','3')

    def test_bilinear_dem_pixel_centers_and_outside_coverage(self):
        grid=np.array([[10.,12.],[14.,16.]])
        affine=[100.,.5,0,200.,0,-.5]
        self.assertAlmostEqual(sample_dem(grid,affine,100.5,199.5),13.)
        self.assertAlmostEqual(sample_dem(grid,affine,100.25,199.75),10.)
        with self.assertRaises(ValueError): sample_dem(grid,affine,99,199.5)
        grid[0,0]=np.nan
        with self.assertRaises(ValueError): sample_dem(grid,affine,100.5,199.5)

    def test_ground_frame_is_right_handed_and_preserves_uphill_slope(self):
        rot=ground_frame([1,0],.2,.1)
        self.assertTrue(np.allclose(rot.T@rot,np.eye(3)))
        self.assertAlmostEqual(np.linalg.det(rot),1.)
        self.assertAlmostEqual(rot[2,0]/rot[0,0],.2)
        self.assertTrue(rot[2,2]>0)

    def test_route_resampling_keeps_endpoints_and_removes_zero_distance(self):
        points=np.array([[0.,0.],[0.,0.],[3.,0.],[3.,4.]])
        sampled,dist=resample_route(points,1.)
        self.assertTrue(np.allclose(sampled[0],points[0]))
        self.assertTrue(np.allclose(sampled[-1],points[-1]))
        self.assertTrue(np.all(np.diff(dist)>0))
        self.assertEqual(dist[-1],7.)
        self.assertTrue(np.allclose(sampled[3],[3,0]))

    def test_flat_terrain_keeps_actual_lens_mount_and_ideal_travel_time(self):
        grid=np.full((100,100),200.)
        trace=make_trajectory(np.array([[2.,2.],[5.,2.]]),grid,[0,.5,0,50,0,-.5],[2,2,200],.15)
        self.assertAlmostEqual(trace[-1]['t_s'],20.)
        self.assertAlmostEqual(trace[0]['camera_position_m'][2],.283)
        self.assertTrue(np.allclose(trace[0]['camera_direction'],[1,0,0]))
        self.assertEqual(trace[0]['distance_m'],0.)
        self.assertAlmostEqual(trace[-1]['distance_m'],3.)
        self.assertTrue(all(np.isfinite(row['rotation_columns']).all() for row in trace))

if __name__=='__main__':unittest.main()
