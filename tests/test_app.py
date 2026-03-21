"""
Test suite for the Mergington High School API.

Tests cover all endpoints with happy paths, error cases, and edge cases:
- GET / - redirect to homepage
- GET /activities - retrieve all activities
- POST /activities/{activity_name}/signup - register student
- DELETE /activities/{activity_name}/participants/{email} - unregister student
"""

import pytest
from starlette.testclient import TestClient


class TestRootRedirect:
    """Tests for the root endpoint GET /"""
    
    def test_root_redirects_to_static_index(self, client: TestClient):
        """Verify that GET / redirects to /static/index.html"""
        response = client.get("/", follow_redirects=False)
        assert response.status_code == 307
        assert response.headers["location"] == "/static/index.html"


class TestGetActivities:
    """Tests for retrieving activities GET /activities"""
    
    def test_get_activities_returns_all_activities(self, client: TestClient):
        """Verify that all activities are returned with correct structure"""
        response = client.get("/activities")
        assert response.status_code == 200
        activities = response.json()
        
        # Verify expected activities exist
        assert "Chess Club" in activities
        assert "Programming Class" in activities
        assert "Gym Class" in activities
        assert len(activities) == 9  # All 9 activities
    
    def test_get_activities_response_structure(self, client: TestClient):
        """Verify that activity objects contain required fields"""
        response = client.get("/activities")
        activities = response.json()
        
        for activity_name, details in activities.items():
            assert isinstance(activity_name, str)
            assert "description" in details
            assert "schedule" in details
            assert "max_participants" in details
            assert "participants" in details
            assert isinstance(details["participants"], list)
            assert isinstance(details["max_participants"], int)
    
    def test_get_activities_participant_counts(self, client: TestClient):
        """Verify that participant lists have expected counts"""
        response = client.get("/activities")
        activities = response.json()
        
        # Chess Club should have 2 participants
        assert len(activities["Chess Club"]["participants"]) == 2
        # Programming Class should have 2 participants
        assert len(activities["Programming Class"]["participants"]) == 2
        # Gym Class should have 2 participants
        assert len(activities["Gym Class"]["participants"]) == 2
    
    def test_get_activities_spot_calculation(self, client: TestClient):
        """Verify that spots available is calculated correctly"""
        response = client.get("/activities")
        activities = response.json()
        
        chess_club = activities["Chess Club"]
        spots_used = len(chess_club["participants"])
        spots_total = chess_club["max_participants"]
        # Frontend calculates: max_participants - len(participants)
        # So verify it's possible to calculate correctly
        assert spots_used <= spots_total
    
    def test_get_activities_max_participants_is_positive(self, client: TestClient):
        """Verify that all activities have valid max_participants"""
        response = client.get("/activities")
        activities = response.json()
        
        for activity_name, details in activities.items():
            assert details["max_participants"] > 0, f"{activity_name} has invalid max_participants"
    
    def test_get_activities_participants_are_emails(self, client: TestClient):
        """Verify that all participants are valid email-like strings"""
        response = client.get("/activities")
        activities = response.json()
        
        for activity_name, details in activities.items():
            for participant in details["participants"]:
                assert isinstance(participant, str)
                assert "@" in participant, f"{participant} is not a valid email"


class TestSignupForActivity:
    """Tests for signing up a student POST /activities/{activity_name}/signup"""
    
    def test_signup_new_student_success(self, client: TestClient):
        """Verify successful signup of a new student"""
        response = client.post(
            "/activities/Chess Club/signup",
            params={"email": "newstudent@mergington.edu"}
        )
        assert response.status_code == 200
        data = response.json()
        assert "message" in data
        assert "newstudent@mergington.edu" in data["message"]
    
    def test_signup_adds_participant_to_list(self, client: TestClient):
        """Verify that signup actually adds the participant"""
        # Initial state
        response = client.get("/activities")
        initial_count = len(response.json()["Chess Club"]["participants"])
        
        # Signup
        client.post(
            "/activities/Chess Club/signup",
            params={"email": "newstudent@mergington.edu"}
        )
        
        # Verify added
        response = client.get("/activities")
        new_count = len(response.json()["Chess Club"]["participants"])
        assert new_count == initial_count + 1
        assert "newstudent@mergington.edu" in response.json()["Chess Club"]["participants"]
    
    def test_signup_updates_availability(self, client: TestClient):
        """Verify that signup decreases available spots"""
        response = client.get("/activities")
        initial_participants = len(response.json()["Gym Class"]["participants"])
        max_capacity = response.json()["Gym Class"]["max_participants"]
        initial_spots = max_capacity - initial_participants
        
        # Signup new student
        client.post(
            "/activities/Gym Class/signup",
            params={"email": "spot.taker@mergington.edu"}
        )
        
        # Verify spots decreased
        response = client.get("/activities")
        new_participants = len(response.json()["Gym Class"]["participants"])
        new_spots = max_capacity - new_participants
        assert new_spots == initial_spots - 1
    
    def test_signup_duplicate_student_returns_400(self, client: TestClient):
        """Verify that duplicate signup returns 400 error"""
        response = client.post(
            "/activities/Chess Club/signup",
            params={"email": "michael@mergington.edu"}  # Already signed up
        )
        assert response.status_code == 400
        data = response.json()
        assert "detail" in data
        assert "already signed up" in data["detail"].lower()
    
    def test_signup_nonexistent_activity_returns_404(self, client: TestClient):
        """Verify that signup for non-existent activity returns 404"""
        response = client.post(
            "/activities/Fake Activity/signup",
            params={"email": "student@mergington.edu"}
        )
        assert response.status_code == 404
        data = response.json()
        assert "detail" in data
        assert "not found" in data["detail"].lower()
    
    def test_signup_with_special_characters_in_email(self, client: TestClient):
        """Verify that emails with special characters are handled"""
        response = client.post(
            "/activities/Chess Club/signup",
            params={"email": "stud.ent+tag@mergington.edu"}
        )
        assert response.status_code == 200
        # Verify added to list
        response = client.get("/activities")
        assert "stud.ent+tag@mergington.edu" in response.json()["Chess Club"]["participants"]
    
    def test_signup_missing_email_parameter(self, client: TestClient):
        """Verify that missing email parameter causes error"""
        response = client.post(
            "/activities/Chess Club/signup"
            # No email parameter
        )
        # Should fail because email is required
        assert response.status_code in [400, 422]  # 400 bad request or 422 validation error
    
    def test_signup_with_url_encoded_activity_name(self, client: TestClient):
        """Verify that URL-encoded activity names work correctly"""
        response = client.post(
            "/activities/Programming%20Class/signup",
            params={"email": "coder@mergington.edu"}
        )
        assert response.status_code == 200
        # Verify added to correct activity
        response = client.get("/activities")
        assert "coder@mergington.edu" in response.json()["Programming Class"]["participants"]


class TestDeleteParticipant:
    """Tests for removing a participant DELETE /activities/{activity_name}/participants/{email}"""
    
    def test_delete_participant_success(self, client: TestClient):
        """Verify successful removal of a participant"""
        response = client.delete(
            "/activities/Chess Club/participants/michael@mergington.edu"
        )
        assert response.status_code == 200
        data = response.json()
        assert "message" in data
        assert "michael@mergington.edu" in data["message"]
    
    def test_delete_removes_participant_from_list(self, client: TestClient):
        """Verify that delete actually removes the participant"""
        # Verify exists initially
        response = client.get("/activities")
        assert "michael@mergington.edu" in response.json()["Chess Club"]["participants"]
        
        # Delete
        client.delete(
            "/activities/Chess Club/participants/michael@mergington.edu"
        )
        
        # Verify removed
        response = client.get("/activities")
        assert "michael@mergington.edu" not in response.json()["Chess Club"]["participants"]
    
    def test_delete_increases_availability(self, client: TestClient):
        """Verify that delete increases available spots"""
        response = client.get("/activities")
        initial_count = len(response.json()["Chess Club"]["participants"])
        
        # Delete
        client.delete(
            "/activities/Chess Club/participants/michael@mergington.edu"
        )
        
        # Verify count decreased
        response = client.get("/activities")
        new_count = len(response.json()["Chess Club"]["participants"])
        assert new_count == initial_count - 1
    
    def test_delete_nonexistent_activity_returns_404(self, client: TestClient):
        """Verify that delete from non-existent activity returns 404"""
        response = client.delete(
            "/activities/Fake Activity/participants/student@mergington.edu"
        )
        assert response.status_code == 404
        data = response.json()
        assert "detail" in data
        assert "not found" in data["detail"].lower()
    
    def test_delete_nonexistent_participant_returns_404(self, client: TestClient):
        """Verify that delete of non-existent participant returns 404"""
        response = client.delete(
            "/activities/Chess Club/participants/notexists@mergington.edu"
        )
        assert response.status_code == 404
        data = response.json()
        assert "detail" in data
    
    def test_delete_with_special_characters_in_email(self, client: TestClient):
        """Verify that special characters in email are handled correctly"""
        # First signup with special characters
        client.post(
            "/activities/Chess Club/signup",
            params={"email": "special+tag@mergington.edu"}
        )
        
        # Then delete
        response = client.delete(
            "/activities/Chess Club/participants/special%2Btag@mergington.edu"  # URL encoded
        )
        assert response.status_code == 200
        
        # Verify removed
        response = client.get("/activities")
        assert "special+tag@mergington.edu" not in response.json()["Chess Club"]["participants"]
    
    def test_delete_with_url_encoded_activity_name(self, client: TestClient):
        """Verify that URL-encoded activity names work in delete"""
        # First add a participant
        client.post(
            "/activities/Programming Class/signup",
            params={"email": "testuser@mergington.edu"}
        )
        
        # Then delete with URL-encoded activity name
        response = client.delete(
            "/activities/Programming%20Class/participants/testuser@mergington.edu"
        )
        assert response.status_code == 200
        
        # Verify removed
        response = client.get("/activities")
        assert "testuser@mergington.edu" not in response.json()["Programming Class"]["participants"]


class TestIntegrationWorkflows:
    """Integration tests combining multiple operations"""
    
    def test_signup_and_delete_workflow(self, client: TestClient):
        """Test complete workflow: signup, verify, delete, verify removal"""
        email = "workflow@mergington.edu"
        activity = "Art Studio"
        
        # Get initial state
        response = client.get("/activities")
        initial_count = len(response.json()[activity]["participants"])
        
        # Signup
        response = client.post(
            f"/activities/{activity}/signup",
            params={"email": email}
        )
        assert response.status_code == 200
        
        # Verify added
        response = client.get("/activities")
        assert len(response.json()[activity]["participants"]) == initial_count + 1
        assert email in response.json()[activity]["participants"]
        
        # Delete
        response = client.delete(
            f"/activities/{activity}/participants/{email}"
        )
        assert response.status_code == 200
        
        # Verify removed
        response = client.get("/activities")
        assert len(response.json()[activity]["participants"]) == initial_count
        assert email not in response.json()[activity]["participants"]
    
    def test_multiple_signups_different_activities(self, client: TestClient):
        """Test that a student can signup for multiple activities"""
        email = "multiactivity@mergington.edu"
        
        # Signup for first activity
        response = client.post(
            "/activities/Chess Club/signup",
            params={"email": email}
        )
        assert response.status_code == 200
        
        # Signup for second activity
        response = client.post(
            "/activities/Music Band/signup",
            params={"email": email}
        )
        assert response.status_code == 200
        
        # Verify in both
        response = client.get("/activities")
        activities = response.json()
        assert email in activities["Chess Club"]["participants"]
        assert email in activities["Music Band"]["participants"]
    
    def test_test_isolation_no_cross_contamination(self, client: TestClient):
        """Verify that test isolation works and tests don't affect each other"""
        # This test modifies data
        client.post(
            "/activities/Science Club/signup",
            params={"email": "isolation.test@mergington.edu"}
        )
        
        # Verify it was added
        response = client.get("/activities")
        assert "isolation.test@mergington.edu" in response.json()["Science Club"]["participants"]
        
        # The conftest fixture should reset after this test, so next test starts fresh
