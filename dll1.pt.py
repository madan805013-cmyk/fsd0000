class Node:
    
    def __init__(self, data):
        self.data = data
        self.next = None
        self.prev = None


class DLL:
    
    def __init__(self):
        self.head = None
        
    def insert(self, data):
        newnode = Node(data)
        
      
        newnode.next = self.head
        
        if self.head is not None:
            self.head.prev = newnode
            
        self.head = newnode
           
    def remove(self):
        if self.head is None:
            return
        
        self.head = self.head.next
        
        if self.head is not None:
            self.head.prev = None
        
    def display(self):
        current = self.head
        while current:
            print(current.data)
            current = current.next


d = DLL()
d.insert(10)
d.insert(20)
d.insert(30)

print("Display:")
d.display()

print("After Remove:")
d.remove()
d.display()
