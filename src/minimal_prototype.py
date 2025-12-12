"""
Minimal Prototype for ANAC - Advanced Video Supervision System
This is a simplified version demonstrating the core concepts.
"""

import asyncio
import json
from datetime import datetime
from typing import Dict, List


class Camera:
    """Simple camera representation"""
    def __init__(self, camera_id: str, name: str, location: str):
        self.id = camera_id
        self.name = name
        self.location = location
        self.status = "active"
        
    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "location": self.location,
            "status": self.status
        }


class Alert:
    """Simple alert representation"""
    def __init__(self, alert_type: str, message: str, severity: str):
        self.id = f"alert_{int(datetime.now().timestamp())}"
        self.type = alert_type
        self.message = message
        self.severity = severity
        self.timestamp = datetime.now().isoformat()
        
    def to_dict(self):
        return {
            "id": self.id,
            "type": self.type,
            "message": self.message,
            "severity": self.severity,
            "timestamp": self.timestamp
        }


class DetectionEvent:
    """Simple detection event representation"""
    def __init__(self, camera_id: str, object_type: str, confidence: float):
        self.id = f"detect_{int(datetime.now().timestamp())}"
        self.camera_id = camera_id
        self.object_type = object_type
        self.confidence = confidence
        self.timestamp = datetime.now().isoformat()
        
    def to_dict(self):
        return {
            "id": self.id,
            "camera_id": self.camera_id,
            "object_type": self.object_type,
            "confidence": self.confidence,
            "timestamp": self.timestamp
        }


class ParkingZone:
    """Simple parking zone representation"""
    def __init__(self, zone_id: str, name: str, capacity: int):
        self.id = zone_id
        self.name = name
        self.capacity = capacity
        self.occupied_spaces = 0
        
    def to_dict(self):
        occupancy_rate = self.occupied_spaces / self.capacity if self.capacity > 0 else 0
        return {
            "id": self.id,
            "name": self.name,
            "capacity": self.capacity,
            "occupied_spaces": self.occupied_spaces,
            "occupancy_rate": occupancy_rate
        }


class VideoSupervisionSystem:
    """Main system class representing the ANAC system"""
    
    def __init__(self):
        self.cameras: List[Camera] = []
        self.alerts: List[Alert] = []
        self.detections: List[DetectionEvent] = []
        self.parking_zones: List[ParkingZone] = []
        self.initialize_system()
        
    def initialize_system(self):
        """Initialize the system with sample data"""
        # Add sample cameras
        self.cameras.extend([
            Camera("cam_001", "Entrance Gate", "Main Entrance"),
            Camera("cam_002", "Parking Lot A", "North Parking"),
            Camera("cam_003", "Security Check", "Terminal 1"),
            Camera("cam_004", "Baggage Claim", "Terminal 2")
        ])
        
        # Add sample parking zones
        self.parking_zones.extend([
            ParkingZone("zone_a", "VIP Parking", 20),
            ParkingZone("zone_b", "General Parking", 100),
            ParkingZone("zone_c", "Short-term Parking", 50)
        ])
        
        print("System initialized with sample data")
        
    async def simulate_detection(self):
        """Simulate a detection event"""
        if self.cameras:
            import random
            camera = random.choice(self.cameras)
            object_types = ["person", "vehicle", "baggage", "safety_equipment"]
            detected_object = random.choice(object_types)
            confidence = round(random.uniform(0.6, 0.95), 2)
            
            detection = DetectionEvent(camera.id, detected_object, confidence)
            self.detections.append(detection)
            
            # Generate alert for certain detections
            if detected_object == "safety_equipment" and confidence < 0.8:
                alert = Alert(
                    "safety_violation",
                    f"Safety equipment detected without proper wear in {camera.name}",
                    "high"
                )
                self.alerts.append(alert)
                
            return detection
            
    async def simulate_parking_change(self):
        """Simulate a parking occupancy change"""
        if self.parking_zones:
            import random
            zone = random.choice(self.parking_zones)
            change = random.choice([-1, 1])
            new_occupied = max(0, min(zone.capacity, zone.occupied_spaces + change))
            zone.occupied_spaces = new_occupied
            
            # Generate alert if zone is nearly full
            occupancy_rate = zone.occupied_spaces / zone.capacity if zone.capacity > 0 else 0
            if occupancy_rate > 0.9:
                alert = Alert(
                    "parking_full",
                    f"Parking zone '{zone.name}' is {int(occupancy_rate*100)}% full",
                    "medium"
                )
                self.alerts.append(alert)
                
            return zone
            
    def get_system_status(self) -> Dict:
        """Get overall system status"""
        active_cameras = len([c for c in self.cameras if c.status == "active"])
        critical_alerts = len([a for a in self.alerts if a.severity == "high"])
        
        return {
            "timestamp": datetime.now().isoformat(),
            "cameras": {
                "total": len(self.cameras),
                "active": active_cameras
            },
            "alerts": {
                "total": len(self.alerts),
                "critical": critical_alerts
            },
            "detections": {
                "total": len(self.detections),
                "today": len([d for d in self.detections if d.timestamp.startswith(datetime.now().strftime("%Y-%m-%d"))])
            },
            "parking": {
                "zones": len(self.parking_zones),
                "total_capacity": sum(z.capacity for z in self.parking_zones),
                "total_occupied": sum(z.occupied_spaces for z in self.parking_zones)
            }
        }
        
    def get_recent_alerts(self, limit: int = 5) -> List[Dict]:
        """Get recent alerts"""
        sorted_alerts = sorted(self.alerts, key=lambda x: x.timestamp, reverse=True)
        return [alert.to_dict() for alert in sorted_alerts[:limit]]
        
    def get_camera_list(self) -> List[Dict]:
        """Get list of cameras"""
        return [camera.to_dict() for camera in self.cameras]
        
    def get_parking_status(self) -> List[Dict]:
        """Get parking zone status"""
        return [zone.to_dict() for zone in self.parking_zones]


class SimpleChatbot:
    """Simple chatbot for the system"""
    
    def __init__(self, system: VideoSupervisionSystem):
        self.system = system
        self.conversation_history = []
        
    async def process_message(self, message: str) -> str:
        """Process a user message and generate response"""
        message = message.lower()
        response = ""
        
        if "camera" in message and "status" in message:
            cameras = self.system.get_camera_list()
            response = f"I found {len(cameras)} cameras in the system:\n"
            for cam in cameras:
                response += f"- {cam['name']} ({cam['location']}): {cam['status']}\n"
                
        elif "alert" in message:
            alerts = self.system.get_recent_alerts()
            if alerts:
                response = f"There are {len(alerts)} recent alerts:\n"
                for alert in alerts:
                    response += f"- [{alert['severity'].upper()}] {alert['message']} ({alert['timestamp'][:19]})\n"
            else:
                response = "There are no recent alerts in the system."
                
        elif "parking" in message:
            zones = self.system.get_parking_status()
            response = "Parking status:\n"
            for zone in zones:
                occupancy = int(zone['occupancy_rate'] * 100)
                response += f"- {zone['name']}: {zone['occupied_spaces']}/{zone['capacity']} spaces ({occupancy}%)\n"
                
        elif "status" in message or "dashboard" in message:
            status = self.system.get_system_status()
            response = f"System Status:\n"
            response += f"- Cameras: {status['cameras']['active']}/{status['cameras']['total']} active\n"
            response += f"- Alerts: {status['alerts']['total']} total ({status['alerts']['critical']} critical)\n"
            response += f"- Detections today: {status['detections']['today']}\n"
            response += f"- Parking: {status['parking']['total_occupied']}/{status['parking']['total_capacity']} spaces occupied\n"
            
        else:
            response = "Hello! I'm the ANAC Assistant. You can ask me about:\n"
            response += "- Camera status\n"
            response += "- Recent alerts\n"
            response += "- Parking occupancy\n"
            response += "- Overall system status\n"
            
        # Save to conversation history
        self.conversation_history.append({
            "user": message,
            "bot": response,
            "timestamp": datetime.now().isoformat()
        })
        
        return response


async def main():
    """Main function to demonstrate the prototype"""
    print("=== ANAC - Advanced Video Supervision System ===")
    print("Initializing system...")
    
    # Initialize system
    system = VideoSupervisionSystem()
    chatbot = SimpleChatbot(system)
    
    # Simulate some activity
    print("\nSimulating system activity...")
    for _ in range(5):
        await system.simulate_detection()
        await system.simulate_parking_change()
        await asyncio.sleep(0.1)  # Small delay
    
    # Show system status
    print("\n" + "="*50)
    print("SYSTEM STATUS")
    print("="*50)
    status = system.get_system_status()
    print(json.dumps(status, indent=2))
    
    # Demonstrate chatbot
    print("\n" + "="*50)
    print("CHATBOT DEMO")
    print("="*50)
    
    demo_questions = [
        "What is the system status?",
        "Show me camera status",
        "Any recent alerts?",
        "How is parking occupancy?"
    ]
    
    for question in demo_questions:
        print(f"\nUser: {question}")
        response = await chatbot.process_message(question)
        print(f"Bot: {response}")
    
    print("\n" + "="*50)
    print("DEMO COMPLETE")
    print("="*50)


if __name__ == "__main__":
    asyncio.run(main())