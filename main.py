import cv2
from ultralytics import YOLO
from kivy.app import App
from kivy.uix.button import Button
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.image import Image
from kivy.clock import Clock
from kivy.graphics.texture import Texture
from kivy.core.window import Window
import tensorflow_lite_support as tflite
import base64
import threading
import requests
import json



# Resize the window to suit the Android screen
Window.size = (375, 600)

# Set up the YOLOv8 model
model = YOLO('yolov8n.pt')
#export the model to tflite format
#model.export(format= 'tflite')



#Fitbit api credentials
clientID = "23Q4PY"
clientSecret = "9732447c943473e06043cf1ed0b886bd"
redirectUrl = "https://objectandroid.com/callback"
authenticationCode = "4c03aef13c3f0222f8532a1b18cc647d7ba5c4ab"

accessToken = None
refereshToken = None
userID = None

# save the access and refresh token in a token.json file
saveToken = "token.json"
def saveTokens(access, refresh):
    tokenData = {"access_token": access, "refresh_token": refresh}
    with open(saveToken, "w") as file:
        json.dump(tokenData, file)

# getFitbitAccessToken function gets the access token
def getFitbitAccessToken():
    global accessToken, refreshToken, userID
    auth_header = base64.b64encode(f"{clientID}:{clientSecret}".encode()).decode()
    headers = {
        "Authorization": f"Basic {auth_header}",
        "Content-Type": "application/x-www-form-urlencoded"
    }
    data = {
        "grant_type": "authorization_code",
        "code": authenticationCode,
        "redirect_uri": redirectUrl
    }
    response = requests.post("https://api.fitbit.com/oauth2/token", headers=headers, data=data)
    if response.status_code == 200:
        tokens = response.json()
        accessToken = tokens["access_token"]
        refreshToken = tokens["refresh_token"]
        userID = tokens.get("user_id")

        #save the recieved access and refresh token in saveToken method
        saveTokens(accessToken, refreshToken)
        print("Access token:", accessToken)
        print("Refresh token:", refreshToken)
    else:
        print("Error getting token:", response.json())
getFitbitAccessToken()   


#this medhod reads the tokens from the saveToken method and loads them when needed. 
def loadTokens():
    global accessToken, refreshToken
    try:
        with open(saveToken, "r") as file:
            tokenData = json.load(file)
            accessToken = tokenData["access_token"]
            refreshToken = tokenData["refresh_token"]
    except FileNotFoundError:
        print("No token file found. authenticate first")

#this method gets the refresh token and refresh it if not existed 
def refreshAccessToken():
    global accessToken, refreshToken
    if not refreshToken:
        print("No refresh token available. authenticate first")
        return

    auth_header = base64.b64encode(f"{clientID}:{clientSecret}".encode()).decode()
    headers = {
        "Authorization": f"Basic {auth_header}",
        "Content-Type": "application/x-www-form-urlencoded"
    }
    data = {"grant_type": "refresh_token", "refresh_token": refreshToken}
    response = requests.post("https://api.fitbit.com/oauth2/token", headers=headers, data=data)
    if response.status_code == 200:
        tokens = response.json()
        accessToken = tokens["access_token"]
        refreshToken = tokens["refresh_token"]
        saveTokens(accessToken, refreshToken)
        print("refreshed access token successfully")
    else:
        print("Error refreshing token:", response.json())
loadTokens()

#call the refereshAccessToken function to referesh the access token everytime the token expires
refreshAccessToken()

cap = cv2.VideoCapture(0)

class ObjectDetection(App):
    def build(self):
        self.boxLayout = BoxLayout(orientation='vertical')
        self.image = Image(
            source='images/detect_objects_image.webp',
            allow_stretch=True,
            size_hint=(1, 0.5),
            keep_ratio=False
        )
        self.title = "Detecting Objects"
        self.boxLayout.add_widget(self.image)

        # Start button to start the detecting functionality
        self.startButton = Button(
            text='Start Detecting',
            font_size=30,
            size_hint=(1, 0.4),
            background_color=[0, 1, 0, 1]
        )

        # When startButton is pressed, call captureObject function
        self.startButton.bind(on_press=self.captureObject)
        self.boxLayout.add_widget(self.startButton)

        # Swap between start and stop buttons
        self.startButton.bind(on_press=self.stopFunction)
        return self.boxLayout


    # To stop detecting and swap between stop button and start button
    def stopFunction(self, func):
        self.stopButton = Button(
            text='Stop Detecting',
            font_size=30,
            pos_hint={"center_x": 0.5, "center_y": 0.5},
            background_color=[1, 0, 0, 1],
            size_hint=(1, 0.4)
        )
        # Add the stopButton to boxLayout
        self.boxLayout.add_widget(self.stopButton)
        # Replace the startButton with stopButton when startButton is clicked
        self.boxLayout.remove_widget(self.startButton)
        # when stopbutton clicked ut should be replaced with startButton
        self.stopButton.bind(on_press=self.startFunction)
        # When stopButton is clicked call the stopCapturing function to stop detecting
        self.stopButton.bind(on_press=self.stopCapturing)


    #start function make visibility for start and stop buttons. 
    def startFunction(self, func):
        # when stopbutton clicked ut should be replaced with startButton
        self.stopButton.bind(on_press=lambda x: self.startButton)
        self.boxLayout.remove_widget(self.stopButton)
        self.boxLayout.add_widget(self.startButton)

    #when this function is called it starts capturing objects
    def captureObject(self, obj):
        Clock.schedule_interval(self.checkFrame, 1.0 / 30.0)

    #when this function called it stops capturing objects 
    def stopCapturing(self, func):
        Clock.unschedule(self.checkFrame)

   
    # Function to send notification to Fitbit
    def SendFitbitNotification(self):
        global accessToken
        if not accessToken:
            print("No access token. authenticate first")
            refreshAccessToken()
        
        url = "https://api.fitbit.com/1/user/-/devices/tracker-alarms.json"
        #url = "https://api.fitbit.com/1/user/-/notifications.json"d

        #headers contains the authorisation 
        headers = {
            "Authorization": f"Bearer {accessToken}",
            "Content-Type": "application/json"
        }
        data = {"message": "Object detected!", "recipient": userID}
        
        response = requests.post(url, headers=headers, json=data)
        if response.status_code == 200:
            print("Notification sent to Fitbit")
        else:
            print("Error sending notification", response.json())


    def checkFrame(self, obj):
        ret, frame = cap.read()
        if ret:
            # Detect objects using YOLOv8
            objectsDetect = model(frame)[0]
                
                # If objects detected vibrate Fitbit
            if  len(objectsDetect.boxes) > 0:
                   threading.Thread(target=self.SendFitbitNotification).start()
            else: 
                print("No objects detected")

            # Draw bounding boxes around the detected objects
            annotated_frame = objectsDetect.plot()

            # Resize the frame
            frame = cv2.resize(annotated_frame, (350, 250))

            # Convert the frame to a texture for Kivy
            bufferConvert = cv2.flip(frame, 0)
            buf = bufferConvert.tostring()
            texture = Texture.create(
                size=(frame.shape[1], frame.shape[0]), colorfmt='bgr')
            texture.blit_buffer(buf, colorfmt='bgr', bufferfmt='ubyte')
            self.image.texture = texture


if __name__ == '__main__':
    ObjectDetection().run()